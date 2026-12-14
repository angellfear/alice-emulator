"""Перехват — только для колонок: фронт TLS и диспетчер решают по адресу клиента (station_peers).

Тесты ходят с loopback, а loopback — всегда эмулятор. Чтобы проверить рамку, реестр в тестах
считает loopback обычным клиентом (Peers): боевое правило не меняется, меняется только
классификация адреса в тестовом экземпляре реестра.
Только локальные серверы: «настоящий Яндекс» — заглушки на 127.0.0.2 (TLS) и aiohttp.
"""
import asyncio
import ssl

from aiohttp import ClientSession

from server_emulator.runtime import Runtime
from server_emulator.server import create_app
from server_emulator.station_peers import OTHER, STATION, StationPeers, normalize
from tests.conftest import listen
from tests.test_device_route_modes import alias_upstream, set_route, start_upstream
from tests.test_front_passthrough import (REAL_BODY, make_cert, start_front, start_real_tls_server,
                                          stop_front, tls_exchange)
from tests.test_front_policy import API, set_policy


class Peers(StationPeers):
    """Реестр теста: loopback — обычный клиент (в бою loopback — всегда эмулятор)."""

    def classify(self, ip):
        text = normalize(ip)
        return STATION if text and self._fresh(text) else OTHER


def gated(tmp_path):
    """Runtime с тестовым реестром адресов: диспетчер и реестр идентичностей работают на нём."""
    runtime = Runtime(tmp_path)
    peers = Peers(runtime.store)
    runtime.station_peers = peers
    runtime.identities.station_peers = peers
    return runtime, peers


async def start_holding_tls_server(tmp_path, port):
    """«Настоящий» сервер, держащий соединение до закрытия с той стороны туннеля:
    сам туннель не заканчивается."""
    cert, key = make_cert(tmp_path, "real-hold", "x.y.example.test", ("x.y.example.test",))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)

    async def handle(reader, writer):
        await reader.read(65536)
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
        await writer.drain()
        await reader.read()
        writer.close()

    return await asyncio.start_server(handle, "127.0.0.2", port, ssl=context)


async def open_tls(port, name, path="/whoami"):
    """TLS через фронт без проверки сертификата → (reader, writer, ответ). Соединение открыто."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    reader, writer = await asyncio.open_connection("127.0.0.1", port, ssl=context, server_hostname=name)
    writer.write(f"GET {path} HTTP/1.1\r\nHost: {name}\r\n\r\n".encode())
    await writer.drain()
    answer = b""
    while b"}" not in answer and not answer.endswith(b"ok"):
        answer += await asyncio.wait_for(reader.read(65536), 10)
    return reader, writer, answer


# --- фронт TLS ------------------------------------------------------------------


async def test_front_serves_only_stations(tmp_path):
    """Посторонний клиент получает эмулятор только на доменах опознавания; обслуживаемый домен
    ведёт к настоящему Яндексу и не помечается как «вне обслуживаемых». Опознанная колонка —
    эмулятор на всех обслуживаемых доменах."""
    runtime = Runtime(tmp_path)
    set_policy(tmp_path, "tunnel", extra=["a.example.test"])
    peers = Peers(runtime.store)
    front, runner, port, _cert = await start_front(
        runtime, tmp_path, {"a.example.test": ["127.0.0.2"], "iot.quasar.yandex.ru": ["127.0.0.2"]},
        extra_sans=("quasar.yandex.net", "iot.quasar.yandex.ru"), station_peers=peers)
    real_server = await start_real_tls_server(tmp_path, port)
    try:
        body, _local = await asyncio.to_thread(tls_exchange, port, "a.example.test", "/whoami")
        assert REAL_BODY in body  # пользовательский список — но клиент не колонка: настоящий Яндекс
        body, _local = await asyncio.to_thread(tls_exchange, port, "iot.quasar.yandex.ru", "/whoami")
        assert REAL_BODY in body  # дополнительный домен — настоящий Яндекс
        body, _local = await asyncio.to_thread(tls_exchange, port, "quasar.yandex.net", "/whoami")
        assert b'"peer"' in body  # домен опознавания — эмулятор: здесь колонка представляется
        assert "a.example.test" not in runtime.front_observed
        assert "iot.quasar.yandex.ru" not in runtime.front_observed
        assert front.tunnels["a.example.test"] == 1 and front.tunnels["iot.quasar.yandex.ru"] == 1
        assert peers.mark("127.0.0.1", sn="SN-GATE", source="query.device_id") is True
        body, _local = await asyncio.to_thread(tls_exchange, port, "a.example.test", "/whoami")
        assert b'"peer"' in body  # колонка — эмулятор
        body, _local = await asyncio.to_thread(tls_exchange, port, "iot.quasar.yandex.ru", "/whoami")
        assert b'"peer"' in body
        # все соединения закрылись (Connection: close) — фронт забыл туннели не-колонки и сами соединения
        await asyncio.sleep(0.3)
        assert front.tunnel_peers == {} and not front.connections
    finally:
        real_server.close()
        await stop_front(front, runner)
        await runtime.close()


async def test_identified_station_loses_its_tunnels(tmp_path):
    """Пока адрес не опознан, его соединения к настоящему Яндексу — туннели; адрес опознан —
    туннели закрываются, переподключение колонки уже приходит эмулятору."""
    runtime = Runtime(tmp_path)
    set_policy(tmp_path, "tunnel", extra=["a.example.test"])
    peers = Peers(runtime.store)
    front, runner, port, _cert = await start_front(runtime, tmp_path, {"a.example.test": ["127.0.0.2"]},
                                                   station_peers=peers)
    real_server = await start_holding_tls_server(tmp_path, port)
    try:
        reader, writer, answer = await open_tls(port, "a.example.test")
        try:
            assert answer.endswith(b"ok")  # настоящий сервер
            assert list(front.tunnel_peers) == ["127.0.0.1"]
            assert peers.mark("127.0.0.1", sn="SN-GATE", source="query.device_id") is True
            assert await asyncio.wait_for(reader.read(), 5) == b""  # эмулятор закрыл туннель
            assert front.tunnel_peers == {}
        finally:
            writer.close()
        _reader, writer, answer = await open_tls(port, "a.example.test")
        writer.close()
        assert b'"peer"' in answer  # колонка — эмулятор
    finally:
        real_server.close()
        await stop_front(front, runner)
        await runtime.close()


# --- диспетчер: HTTP-порт и опознание -------------------------------------------


async def test_non_station_http_goes_upstream(tmp_path):
    """HTTP-порт: посторонний клиент по имени Яндекса вне доменов опознавания получает настоящий
    ответ — без регистрации устройства и без журнала; домен опознавания и имя самого эмулятора —
    эмулятор; колонка — эмулятор везде."""
    runtime, peers = gated(tmp_path)
    calls = []
    upstream_runner, port = await start_upstream(calls)
    alias_upstream(runtime, port)
    runtime.settings["aliases"]["iot.quasar.yandex.ru"] = f"http://127.0.0.1:{port}"
    runner, url = await listen(create_app(runtime=runtime))
    try:
        async with ClientSession() as client:
            async with client.get(url + "/unknown/path", headers={"Host": "iot.quasar.yandex.ru",
                                                                  "X-YaQuasarDeviceId": "pc-id"}) as response:
                assert (await response.json()) == {"from": "upstream", "path": "/unknown/path"}
            assert not any(device["sn"] == "pc-id" for device in runtime.identities.data["devices"])
            assert (await runtime.upstream.journal.list())["total"] == 0
            async with client.get(url + "/unknown/path", headers={"Host": "quasar.yandex.net"}) as response:
                assert response.status == 404  # домен опознавания — эмулятор
            async with client.get(url + "/unknown/path") as response:
                assert response.status == 404  # имя самого эмулятора (IP) — эмулятор
            async with client.get(url + "/unknown/path", headers={"Host": "alica.lan"}) as response:
                assert response.status == 404  # локальный домен — эмулятор
            assert peers.mark("127.0.0.1", sn="SN-GATE") is True
            async with client.get(url + "/unknown/path", headers={"Host": "iot.quasar.yandex.ru"}) as response:
                assert (await response.json())["error"] == "emulator_handler_not_found"
            assert calls == [("http", "/unknown/path")]
    finally:
        await upstream_runner.cleanup()
        await runner.cleanup()
        await runtime.close()


async def test_get_sync_info_identifies_station_in_any_route(tmp_path):
    """Опрос конфига — представление колонки в любом маршруте: адрес соединения становится адресом
    колонки — и для только что зарегистрированного устройства («Эмуляция»), и в «Прозрачно»."""
    runtime, peers = gated(tmp_path)
    calls = []
    upstream_runner, port = await start_upstream(calls)
    alias_upstream(runtime, port)
    runner, url = await listen(create_app(runtime=runtime))
    sync = url + "/get_sync_info?device_id=SN-GATE&platform=chiron&version=1&locale=ru"
    headers = {"Host": "quasar.yandex.net"}
    try:
        async with ClientSession() as client:
            async with client.get(sync, headers=headers) as response:
                # устройство без владельца: честный отказ — но адрес соединения уже опознан
                assert response.status == 403
                assert (await response.json())["error"] == "device_not_assigned"
            assert peers.classify("127.0.0.1") == STATION
            assert runtime.identities.activity["SN-GATE"]["ip"] == "127.0.0.1"
            assert peers.forget("127.0.0.1") is True
            set_route(runtime, "SN-GATE", "proxy")
            async with client.get(sync, headers=headers) as response:
                assert (await response.json())["from"] == "upstream"  # «Прозрачно»: ответ Яндекса
            assert peers.classify("127.0.0.1") == STATION
            assert peers.entries()[0]["source"] == "query.device_id"  # канал опознания подписан точно
    finally:
        await upstream_runner.cleanup()
        await runner.cleanup()
        await runtime.close()


# --- панель ----------------------------------------------------------------------


async def test_station_ip_api(tmp_path):
    """API панели: список адресов колонок в снимке реестра; «считать колонкой» (вручную, без
    срока) и «забыть» действуют сразу; не адрес — 400."""
    runtime = Runtime(tmp_path)
    runner, url = await listen(create_app(runtime=runtime))
    try:
        async with ClientSession() as client:
            async with client.get(url + "/emulator/api/identities") as response:
                assert (await response.json())["station_ips"] == []
            body = {"ip": "192.0.2.10", "sn": "SN-API", "on": True}
            async with client.put(url + "/emulator/api/station_ip", headers=API, json=body) as response:
                assert await response.json() == {"ip": "192.0.2.10", "station": True}
            assert runtime.station_peers.intercept("192.0.2.10", "iot.quasar.yandex.ru") is True
            async with client.get(url + "/emulator/api/identities") as response:
                entry = (await response.json())["station_ips"][0]
            assert (entry["ip"], entry["sn"], entry["manual"]) == ("192.0.2.10", "SN-API", True)
            async with client.put(url + "/emulator/api/station_ip", headers=API,
                                  json={"ip": "192.0.2.10", "on": False}) as response:
                assert await response.json() == {"ip": "192.0.2.10", "station": False}
            assert runtime.station_peers.intercept("192.0.2.10", "iot.quasar.yandex.ru") is False
            async with client.put(url + "/emulator/api/station_ip", headers=API,
                                  json={"ip": "не адрес", "on": True}) as response:
                assert response.status == 400
    finally:
        await runner.cleanup()
        await runtime.close()
