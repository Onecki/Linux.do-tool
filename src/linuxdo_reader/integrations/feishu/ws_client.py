from __future__ import annotations

import base64
import json
import hashlib
import logging
import random
import ssl
import threading
import time
from dataclasses import dataclass, field
from collections.abc import Callable

import httpx
import websocket
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

from ...config.settings import load_settings
from .cards import build_action_result_card
from .callbacks import parse_callback

logger = logging.getLogger(__name__)


_FEISHU_DOMAIN = "https://open.feishu.cn"
_WS_ENDPOINT_URI = "/callback/ws/endpoint"

_FRAME_TYPE_CONTROL = 0
_FRAME_TYPE_DATA = 1

_HEADER_TYPE = "type"
_HEADER_MESSAGE_ID = "message_id"
_HEADER_SUM = "sum"
_HEADER_SEQ = "seq"
_HEADER_TRACE_ID = "trace_id"
_HEADER_BIZ_RT = "biz_rt"

_MESSAGE_EVENT = "event"
_MESSAGE_CARD = "card"
_MESSAGE_PING = "ping"
_MESSAGE_PONG = "pong"


@dataclass(slots=True)
class _WSConnectConfig:
    """飞书长连接配置。"""

    url: str
    service_id: str
    ping_interval: int
    reconnect_count: int
    reconnect_interval: int
    reconnect_nonce: int


@dataclass(slots=True)
class _PendingFrame:
    """分片事件缓存。"""

    total: int
    trace_id: str
    message_id: str
    created_at: float = field(default_factory=time.time)
    chunks: list[bytes | None] = field(default_factory=list)


class _FrameCache:
    """按 message_id 拼接飞书分片帧。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frames: dict[str, _PendingFrame] = {}

    def merge(self, message_id: str, total: int, seq: int, trace_id: str, data: bytes) -> dict | None:
        with self._lock:
            frame = self._frames.get(message_id)
            if frame is None:
                frame = _PendingFrame(total=max(1, total), trace_id=trace_id, message_id=message_id, chunks=[None] * max(1, total))
                self._frames[message_id] = frame
            if total > frame.total:
                frame.total = total
                if len(frame.chunks) < total:
                    frame.chunks.extend([None] * (total - len(frame.chunks)))
            if seq >= len(frame.chunks):
                frame.chunks.extend([None] * (seq + 1 - len(frame.chunks)))
            frame.chunks[seq] = data
            if any(chunk is None for chunk in frame.chunks[: frame.total]):
                return None
            merged = b"".join(chunk or b"" for chunk in frame.chunks[: frame.total])
            self._frames.pop(message_id, None)
        return json.loads(merged.decode("utf-8"))

    def sweep(self, expire_seconds: int = 10) -> None:
        now = time.time()
        with self._lock:
            stale = [key for key, frame in self._frames.items() if now - frame.created_at > expire_seconds]
            for key in stale:
                self._frames.pop(key, None)


def _encode_varint(value: int) -> bytes:
    value = int(value)
    out = bytearray()
    while True:
        to_write = value & 0x7F
        value >>= 7
        if value:
            out.append(to_write | 0x80)
        else:
            out.append(to_write)
            return bytes(out)


def _decode_varint(data: bytes, index: int) -> tuple[int, int]:
    shift = 0
    value = 0
    while True:
        if index >= len(data):
            raise ValueError("varint 越界")
        byte = data[index]
        index += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, index
        shift += 7


def _encode_key(field_number: int, wire_type: int) -> bytes:
    return _encode_varint((field_number << 3) | wire_type)


def _read_length_delimited(data: bytes, index: int) -> tuple[bytes, int]:
    length, index = _decode_varint(data, index)
    end = index + length
    if end > len(data):
        raise ValueError("长度字段越界")
    return data[index:end], end


def _skip_field(data: bytes, index: int, wire_type: int) -> int:
    if wire_type == 0:
        _, index = _decode_varint(data, index)
        return index
    if wire_type == 1:
        return index + 8
    if wire_type == 2:
        chunk, index = _read_length_delimited(data, index)
        return index
    if wire_type == 5:
        return index + 4
    raise ValueError(f"不支持的 protobuf wire type: {wire_type}")


def _encode_header(key: str, value: str) -> bytes:
    payload = bytearray()
    payload.extend(_encode_key(1, 2))
    payload.extend(_encode_varint(len(key.encode("utf-8"))))
    payload.extend(key.encode("utf-8"))
    payload.extend(_encode_key(2, 2))
    payload.extend(_encode_varint(len(value.encode("utf-8"))))
    payload.extend(value.encode("utf-8"))
    return bytes(payload)


def _decode_header(data: bytes) -> dict:
    index = 0
    result: dict[str, str] = {}
    while index < len(data):
        tag, index = _decode_varint(data, index)
        field_number = tag >> 3
        wire_type = tag & 0x07
        if field_number in {1, 2} and wire_type == 2:
            chunk, index = _read_length_delimited(data, index)
            value = chunk.decode("utf-8")
            if field_number == 1:
                result["key"] = value
            else:
                result["value"] = value
            continue
        index = _skip_field(data, index, wire_type)
    return result


def _encode_frame(frame: dict) -> bytes:
    payload = bytearray()
    payload.extend(_encode_key(1, 0))
    payload.extend(_encode_varint(int(frame.get("SeqID", 0))))
    payload.extend(_encode_key(2, 0))
    payload.extend(_encode_varint(int(frame.get("LogID", 0))))
    payload.extend(_encode_key(3, 0))
    payload.extend(_encode_varint(int(frame.get("service", 0))))
    payload.extend(_encode_key(4, 0))
    payload.extend(_encode_varint(int(frame.get("method", 0))))
    for header in frame.get("headers", []) or []:
        header_bytes = _encode_header(str(header.get("key", "")), str(header.get("value", "")))
        payload.extend(_encode_key(5, 2))
        payload.extend(_encode_varint(len(header_bytes)))
        payload.extend(header_bytes)
    if "payloadEncoding" in frame:
        encoded = str(frame.get("payloadEncoding") or "").encode("utf-8")
        payload.extend(_encode_key(6, 2))
        payload.extend(_encode_varint(len(encoded)))
        payload.extend(encoded)
    if "payloadType" in frame:
        encoded = str(frame.get("payloadType") or "").encode("utf-8")
        payload.extend(_encode_key(7, 2))
        payload.extend(_encode_varint(len(encoded)))
        payload.extend(encoded)
    if "payload" in frame:
        raw = frame.get("payload") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        payload.extend(_encode_key(8, 2))
        payload.extend(_encode_varint(len(raw)))
        payload.extend(raw)
    if "LogIDNew" in frame:
        encoded = str(frame.get("LogIDNew") or "").encode("utf-8")
        payload.extend(_encode_key(9, 2))
        payload.extend(_encode_varint(len(encoded)))
        payload.extend(encoded)
    return bytes(payload)


def _decode_frame(data: bytes) -> dict:
    index = 0
    frame: dict = {"headers": []}
    while index < len(data):
        tag, index = _decode_varint(data, index)
        field_number = tag >> 3
        wire_type = tag & 0x07
        if field_number in {1, 2, 3, 4} and wire_type == 0:
            value, index = _decode_varint(data, index)
            if field_number == 1:
                frame["SeqID"] = value
            elif field_number == 2:
                frame["LogID"] = value
            elif field_number == 3:
                frame["service"] = value
            else:
                frame["method"] = value
            continue
        if field_number == 5 and wire_type == 2:
            chunk, index = _read_length_delimited(data, index)
            frame["headers"].append(_decode_header(chunk))
            continue
        if field_number in {6, 7, 9} and wire_type == 2:
            chunk, index = _read_length_delimited(data, index)
            text = chunk.decode("utf-8")
            if field_number == 6:
                frame["payloadEncoding"] = text
            elif field_number == 7:
                frame["payloadType"] = text
            else:
                frame["LogIDNew"] = text
            continue
        if field_number == 8 and wire_type == 2:
            chunk, index = _read_length_delimited(data, index)
            frame["payload"] = chunk
            continue
        index = _skip_field(data, index, wire_type)
    frame.setdefault("SeqID", 0)
    frame.setdefault("LogID", 0)
    frame.setdefault("service", 0)
    frame.setdefault("method", 0)
    frame.setdefault("payload", b"")
    return frame


def _decrypt_payload(encrypt_key: str, encrypted_text: str) -> dict:
    if not encrypt_key:
        return {}
    key = hashlib.sha256(encrypt_key.encode("utf-8")).digest()
    encrypted = base64.b64decode(encrypted_text)
    iv = encrypted[:16]
    ciphertext = encrypted[16:]
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = PKCS7(128).unpadder()
    plain = unpadder.update(padded) + unpadder.finalize()
    return json.loads(plain.decode("utf-8"))


def _flatten_event(payload: dict, encrypt_key: str) -> dict:
    target = dict(payload)
    if "encrypt" in target and target["encrypt"]:
        encrypted = target.pop("encrypt")
        try:
            decrypted = _decrypt_payload(encrypt_key, encrypted)
            target = {**decrypted, **target}
        except Exception:
            logger.exception("飞书事件解密失败")
            return {}
    if "schema" in target:
        header = target.get("header") or {}
        event = target.get("event") or {}
        rest = {k: v for k, v in target.items() if k not in {"header", "event"}}
        return {"_event_type": header.get("event_type"), **rest, **header, **event}
    event = target.get("event") or {}
    rest = {k: v for k, v in target.items() if k != "event"}
    return {"_event_type": event.get("type"), **event, **rest}


class FeishuWsClient:
    """飞书长连接客户端。"""

    def __init__(self, publish_handler: Callable[[dict], str]) -> None:
        self._settings = load_settings()
        self._publish_handler = publish_handler
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._ws_app: websocket.WebSocketApp | None = None
        self._ws_lock = threading.Lock()
        self._cache = _FrameCache()
        self._current_config: _WSConnectConfig | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        if not self._settings.feishu_use_websocket:
            logger.info("飞书长连接未启用，已跳过")
            return
        if not (self._settings.feishu_app_id and self._settings.feishu_app_secret):
            logger.warning("飞书长连接缺少 app id / secret，已跳过")
            return
        self._thread = threading.Thread(target=self._run, name="feishu-ws-client", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        with self._ws_lock:
            if self._ws_app is not None:
                try:
                    self._ws_app.close()
                except Exception:
                    logger.debug("关闭飞书长连接失败，已忽略", exc_info=True)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def _run(self) -> None:
        logger.info("启动飞书长连接客户端")
        while not self._stop_event.is_set():
            try:
                config = self._pull_connect_config()
                if config is None:
                    time.sleep(10)
                    continue
                self._current_config = config
                self._connect_and_listen(config)
            except Exception:
                logger.exception("飞书长连接发生异常")
            if self._stop_event.is_set():
                break
            sleep_seconds = 10
            if self._current_config is not None:
                sleep_seconds = max(1, self._current_config.reconnect_interval + int(random.random() * max(1, self._current_config.reconnect_nonce)))
            time.sleep(sleep_seconds)

    def _pull_connect_config(self) -> _WSConnectConfig | None:
        url = f"{_FEISHU_DOMAIN}{_WS_ENDPOINT_URI}"
        response = httpx.post(
            url,
            json={"AppID": self._settings.feishu_app_id, "AppSecret": self._settings.feishu_app_secret},
            headers={"locale": "zh", "User-Agent": "LinuxDoAutoReader/2.0"},
            timeout=15.0,
        )
        data = response.json()
        if response.status_code >= 400 or data.get("code") != 0:
            logger.error("拉取飞书长连接配置失败：%s", data.get("msg") or response.status_code)
            return None
        payload = data.get("data") or {}
        connect_url = str(payload.get("URL") or "")
        client_config = payload.get("ClientConfig") or {}
        if not connect_url:
            logger.error("飞书长连接配置缺少 URL")
            return None
        device_id = ""
        service_id = ""
        if "?" in connect_url:
            query = connect_url.split("?", 1)[1]
            for part in query.split("&"):
                if "=" not in part:
                    continue
                key, value = part.split("=", 1)
                if key == "device_id":
                    device_id = value
                elif key == "service_id":
                    service_id = value
        logger.info(
            "飞书长连接配置已获取",
            extra={"device_id": device_id, "service_id": service_id, "ping_interval": client_config.get("PingInterval")},
        )
        return _WSConnectConfig(
            url=connect_url,
            service_id=service_id,
            ping_interval=max(5, int(client_config.get("PingInterval") or 30)),
            reconnect_count=int(client_config.get("ReconnectCount") or -1),
            reconnect_interval=max(1, int(client_config.get("ReconnectInterval") or 5)),
            reconnect_nonce=max(0, int(client_config.get("ReconnectNonce") or 0)),
        )

    def _connect_and_listen(self, config: _WSConnectConfig) -> None:
        ws_app = websocket.WebSocketApp(
            config.url,
            on_open=lambda ws: self._on_open(ws, config),
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )
        with self._ws_lock:
            self._ws_app = ws_app
        ws_app.run_forever(sslopt={"cert_reqs": ssl.CERT_REQUIRED}, ping_interval=None, ping_timeout=None)
        with self._ws_lock:
            if self._ws_app is ws_app:
                self._ws_app = None

    def _on_open(self, ws: websocket.WebSocketApp, config: _WSConnectConfig) -> None:
        logger.info("飞书长连接已建立")
        self._send_ping(ws, config)
        threading.Thread(target=self._ping_loop, args=(ws, config), daemon=True).start()

    def _ping_loop(self, ws: websocket.WebSocketApp, config: _WSConnectConfig) -> None:
        while not self._stop_event.is_set() and ws.keep_running:
            current = self._current_config or config
            if self._stop_event.wait(timeout=max(1, current.ping_interval)):
                break
            if self._stop_event.is_set() or not ws.keep_running:
                break
            self._send_ping(ws, current)

    def _send_ping(self, ws: websocket.WebSocketApp, config: _WSConnectConfig) -> None:
        try:
            frame = {
                "SeqID": 0,
                "LogID": 0,
                "service": int(config.service_id or 0),
                "method": _FRAME_TYPE_CONTROL,
                "headers": [{"key": _HEADER_TYPE, "value": _MESSAGE_PING}],
                "payload": b"",
            }
            ws.send(_encode_frame(frame), opcode=websocket.ABNF.OPCODE_BINARY)
        except Exception:
            logger.debug("发送飞书 ping 失败", exc_info=True)

    def _on_message(self, ws: websocket.WebSocketApp, message: bytes | str) -> None:
        try:
            if isinstance(message, str):
                raw = message.encode("utf-8")
            else:
                raw = message
            frame = _decode_frame(raw)
            headers = {str(item.get("key", "")): str(item.get("value", "")) for item in frame.get("headers", [])}
            frame_type = int(frame.get("method") or 0)
            payload = frame.get("payload") or b""
            if frame_type == _FRAME_TYPE_CONTROL:
                self._handle_control(headers, payload)
                return
            if frame_type != _FRAME_TYPE_DATA:
                return
            merged = self._cache.merge(
                message_id=str(headers.get(_HEADER_MESSAGE_ID) or ""),
                total=int(headers.get(_HEADER_SUM) or 1),
                seq=int(headers.get(_HEADER_SEQ) or 0),
                trace_id=str(headers.get(_HEADER_TRACE_ID) or ""),
                data=payload,
            )
            if merged is None:
                return
            start = time.time()
            result = self._handle_event(merged)
            end = time.time()
            resp_payload: dict = {"code": 0}
            if result is not None:
                resp_payload["data"] = base64.b64encode(json.dumps(result, ensure_ascii=False).encode("utf-8")).decode("utf-8")
            resp_frame = {
                **frame,
                "headers": [*frame.get("headers", []), {"key": _HEADER_BIZ_RT, "value": str(start - end)}],
                "payload": json.dumps(resp_payload, ensure_ascii=False).encode("utf-8"),
            }
            ws.send(_encode_frame(resp_frame), opcode=websocket.ABNF.OPCODE_BINARY)
        except Exception:
            logger.exception("处理飞书长连接消息失败")

    def _handle_control(self, headers: dict[str, str], payload: bytes) -> None:
        msg_type = headers.get(_HEADER_TYPE, "")
        if msg_type == _MESSAGE_PING:
            return
        if msg_type != _MESSAGE_PONG or not payload:
            return
        try:
            data = json.loads(payload.decode("utf-8"))
        except Exception:
            logger.debug("飞书 pong 载荷解析失败", exc_info=True)
            return
        interval = int(data.get("PingInterval") or 0)
        reconnect_count = int(data.get("ReconnectCount") or -1)
        reconnect_interval = int(data.get("ReconnectInterval") or 5)
        reconnect_nonce = int(data.get("ReconnectNonce") or 0)
        if interval > 0 and self._current_config is not None:
            self._current_config = _WSConnectConfig(
                url=self._current_config.url,
                service_id=self._current_config.service_id,
                ping_interval=interval,
                reconnect_count=reconnect_count,
                reconnect_interval=max(1, reconnect_interval),
                reconnect_nonce=max(0, reconnect_nonce),
            )
        logger.debug("收到飞书 pong，已更新长连接参数")

    def _handle_event(self, payload: dict) -> dict | None:
        flat = _flatten_event(payload, self._settings.feishu_encrypt_key)
        event_type = str(flat.get("_event_type") or "")
        if event_type == "app_ticket":
            logger.debug("收到飞书 app_ticket")
            return None
        if event_type != "card.action.trigger":
            logger.debug("忽略飞书事件类型：%s", event_type)
            return None
        action = parse_callback(flat)
        if not action:
            return build_action_result_card("缺少卡片操作参数", template="red")
        threading.Thread(target=self._dispatch_action, args=(action,), daemon=True).start()
        return build_action_result_card("已收到，正在处理，完成后会在群里通知", template="blue")

    def _dispatch_action(self, action: dict) -> None:
        try:
            message = self._publish_handler(action)
            logger.info("飞书卡片动作已处理：%s", message)
        except Exception as exc:
            logger.exception("飞书卡片动作处理失败")
            try:
                from .client import FeishuClient

                FeishuClient().notify(f"发布失败：{exc}")
            except Exception:
                logger.debug("发送飞书失败通知失败，已忽略", exc_info=True)

    def _on_error(self, _ws: websocket.WebSocketApp, error: object) -> None:
        if self._stop_event.is_set():
            return
        logger.error("飞书长连接异常：%s", error)

    def _on_close(self, _ws: websocket.WebSocketApp, status_code: int | None, message: str | None) -> None:
        if self._stop_event.is_set():
            return
        logger.warning("飞书长连接已关闭：%s %s", status_code, message)
