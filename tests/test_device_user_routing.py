"""Per-Echo user mapping, isolation, and fail-closed behavior."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from threading import Event
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from skill import device_mapping, ma_control
from skill import voice_music as v
from test_radio import handler_input


def test_mapping_migrates_without_losing_legacy_entries():
    device_mapping.set_player_for_device("echo-a", "player-a")
    device_mapping.set_player_for_device("echo-b", "player-b", "user-b")
    assert device_mapping.get_route("echo-a") == ("player-a", None)
    assert device_mapping.get_route("echo-b") == ("player-b", "user-b")
    device_mapping.set_player_for_device("echo-b", "player-new")
    assert device_mapping.get_route("echo-b") == ("player-new", "user-b")
    device_mapping.set_player_for_device("echo-b", "player-new", None)
    assert device_mapping.load_mapping()["echo-b"] == "player-new"


def test_device_page_user_mapping(client, monkeypatch):
    auth = {"Authorization": "Basic dGVzdC11c2VyOnRlc3QtcGFzc3dvcmQ="}
    device_mapping.set_player_for_device("echo-a", "player-a")
    monkeypatch.setattr(
        ma_control,
        "list_ma_players",
        lambda: [{"player_id": "player-a", "name": "Player A"}],
    )
    monkeypatch.setattr(
        ma_control,
        "list_ma_users",
        lambda: [{"user_id": "user-a", "name": "User A"}],
    )
    page = client.get("/devices", headers=auth).get_data(as_text=True)
    assert 'name="user_id"' in page
    assert "User A" in page
    form = {"device_id": "echo-a", "player_id": "player-a"}
    client.post("/devices", headers=auth, data={**form, "user_id": "user-a"})
    assert device_mapping.get_route("echo-a") == ("player-a", "user-a")
    result = client.post("/devices", headers=auth, data={**form, "user_id": "missing"})
    assert "unknown-user" in result.headers["Location"]
    monkeypatch.setattr(ma_control, "list_ma_users", lambda: None)
    client.post("/devices", headers=auth, data=form)
    assert device_mapping.get_route("echo-a") == ("player-a", "user-a")


def test_two_voice_requests_keep_user_through_deferred_playback(monkeypatch):
    devices = ("echo-a", "echo-b")
    for suffix in ("a", "b"):
        device_mapping.set_player_for_device(
            "echo-" + suffix, "player-" + suffix, "user-" + suffix
        )
    searches = []
    writes = []
    done = {suffix: Event() for suffix in ("a", "b")}

    async def library(**kwargs):
        searches.append(("library", kwargs["user"]))
        return []

    async def search(query, **kwargs):
        searches.append(("search", kwargs["user"]))
        await asyncio.sleep(0.01)
        return NS(
            audiobooks=[NS(name=query, uri=f"provider://audiobook/{query}", artists=[])]
        )

    async def queue(player):
        return NS(queue_id=player)

    async def play(command, **kwargs):
        writes.append((command, kwargs["queue_id"], kwargs["user"], kwargs["media"]))
        done[kwargs["queue_id"][-1]].set()

    client = NS(
        music=NS(get_library_audiobooks=library, search=search),
        player_queues=NS(get_active_queue=queue),
        send_command=play,
    )

    @asynccontextmanager
    async def connection():
        yield client

    monkeypatch.setattr(v, "connection", connection)
    monkeypatch.setattr(v, "speaking_time", lambda message: 0)

    def invoke(device):
        query = "Story " + device[-1]
        hi = handler_input("PlayAudiobookIntent", query)
        hi.request_envelope.context.system.device.device_id = device
        v.VoiceMusicHandler().handle(hi)
        assert v.user_args() == {}

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(invoke, devices))
    assert all(event.wait(5) for event in done.values())
    assert sorted(searches) == [
        ("library", "user-a"),
        ("library", "user-b"),
        ("search", "user-a"),
        ("search", "user-b"),
    ]
    assert sorted(writes) == [
        (
            "player_queues/play_media",
            "player-a",
            "user-a",
            "provider://audiobook/Story a",
        ),
        (
            "player_queues/play_media",
            "player-b",
            "user-b",
            "provider://audiobook/Story b",
        ),
    ]


def test_disabled_user_never_reaches_search(monkeypatch):
    monkeypatch.setattr(v, "get_env_secret", lambda _name: "configured")
    fake = NS(
        server_info=NS(schema_version=35),
        auth=NS(get_user=AsyncMock(return_value=NS(enabled=False))),
    )

    class Manager:
        async def __aenter__(self):
            return fake

        async def __aexit__(self, *exc):
            return None

    monkeypatch.setattr(v.aiohttp, "ClientSession", Manager)
    monkeypatch.setattr(v, "MusicAssistantClient", lambda *args, **kwargs: Manager())

    async def attempt():
        with v.user_route("player-a", "user-a"):
            with pytest.raises(ValueError, match="unavailable"):
                async with v.connection():
                    pytest.fail("Disabled user reached Music Assistant commands")

    asyncio.run(attempt())
    assert v.user_args() == {}
