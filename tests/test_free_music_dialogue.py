"""German free music dialogue, independent of the audiobook and playback intents."""

import json
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import pytest
from music_assistant_models.enums import MediaType

from skill import voice_music as v
from test_radio import handler_input, run_async


def item(name, uri, artists=()):
    return NS(
        name=name,
        uri=uri,
        available=True,
        artists=[NS(name=artist) for artist in artists],
    )


def client_for(**results):
    return NS(
        music=NS(
            search=AsyncMock(return_value=NS(**results)),
            get_library_tracks=AsyncMock(return_value=[]),
            get_library_playlists=AsyncMock(return_value=[]),
        ),
        player_queues=NS(get_active_queue=AsyncMock(return_value=NS(queue_id="q"))),
    )


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Popmusik", ("genre", "pop")),
        ("Hip-Hop", ("genre", "hip hop")),
        ("Rockmusik", ("genre", "rock")),
        ("Genre Blues", ("genre", "Blues")),
        ("Meine Lieblingslieder", ("favorites", "")),
        ("Meine Playlist Sommer", ("saved_playlist", "Sommer")),
        ("Musik von Taylor Swift", ("artist", "Taylor Swift")),
        ("Lied Hello von Adele", ("track", "Hello von Adele")),
        ("Taylor Swift", ("free", "Taylor Swift")),
    ],
)
def test_free_music_request(query, expected):
    assert v.free_music_request(query) == expected


@run_async
async def test_genre_uses_relevant_catalogue_playlist_in_user_context():
    client = client_for(
        playlists=[
            item("K-Pop", "provider://playlist/kpop"),
            item("Rock Hits", "provider://playlist/rock"),
            item("Pop Hits", "provider://playlist/pop"),
        ]
    )
    with v.user_route("echo-henri", "henri"):
        kind, found = await v.find_free_music(client, "pop", "genre")
    assert (kind, found.uri) == ("playlist", "provider://playlist/pop")
    client.music.search.assert_awaited_once_with(
        "pop", media_types=[MediaType.PLAYLIST], limit=25, user="henri"
    )


@run_async
async def test_free_artist_or_song_uses_available_exact_match():
    artist = item("Taylor Swift", "provider://artist/1")
    track = item("Shake It Off", "provider://track/1", ["Taylor Swift"])
    client = client_for(artists=[artist], tracks=[track])
    with v.user_route("echo-lotte", "lotte"):
        assert await v.find_free_music(client, "Taylor Swift", "free") == (
            "artist",
            artist,
        )
        assert await v.find_free_music(client, "Shake It Off", "free") == (
            "track",
            track,
        )
    for call in client.music.search.await_args_list:
        assert call.kwargs["user"] == "lotte"


@run_async
async def test_ambiguous_song_does_not_choose_unrelated_artist():
    client = client_for(
        tracks=[
            item("Hello", "provider://track/1", ["Adele"]),
            item("Hello", "provider://track/2", ["Lionel Richie"]),
        ]
    )
    with pytest.raises(ValueError, match="Mehrere"):
        await v.find_free_music(client, "Hello", "free")
    with pytest.raises(ValueError, match="Keine"):
        await v.find_free_music(client, "Missing", "free")
    assert v.title_and_artist("Hello von Adele") == ("Hello", "Adele")


@run_async
async def test_favorites_and_saved_playlist_stay_in_mapped_user_context(monkeypatch):
    client = client_for()
    client.music.get_library_tracks.return_value = [item("Song", "track://one")]
    client.music.get_library_playlists.return_value = [
        item("Sommer", "playlist://summer")
    ]

    @asynccontextmanager
    async def connection():
        yield client

    monkeypatch.setattr(v, "connection", connection)
    with v.user_route("echo", "child"):
        favorite = await v.prepare_music(
            "echo", "Meine Lieblingslieder", "free", locale="de-DE"
        )
        playlist = await v.prepare_music(
            "echo", "Meine Playlist Sommer", "free", locale="de-DE"
        )
    assert favorite["media"] == ["track://one"]
    assert favorite["announcement"] == "Ich spiele deine Lieblingslieder."
    assert playlist["media"] == "playlist://summer"
    assert playlist["announcement"] == "Ich spiele die Playlist Sommer."
    client.music.get_library_tracks.assert_awaited_once_with(
        favorite=True, limit=500, user="child"
    )
    client.music.get_library_playlists.assert_awaited_once_with(
        search="Sommer", limit=25, user="child"
    )


def test_music_dialog_prompt_is_distinct():
    hi = handler_input(v.FREE_MUSIC_INTENT)
    hi.request_envelope.request.locale = "de-DE"
    with (
        patch.object(v.device_mapping, "get_route", return_value=("echo", "child")),
        patch.object(v, "prepare_music", AsyncMock()) as prepare,
    ):
        assert v.VoiceMusicHandler().can_handle(hi)
        v.VoiceMusicHandler().handle(hi)
    hi.response_builder.speak.assert_called_once_with("Was möchtest du hören?")
    hi.response_builder.ask.assert_called_once_with("Was möchtest du hören?")
    directive = hi.response_builder.add_directive.call_args.args[0]
    assert directive.slot_to_elicit == "query"
    hi.response_builder.set_should_end_session.assert_called_once_with(False)
    prepare.assert_not_awaited()


@pytest.mark.parametrize("user", ["henri", "lotte"])
def test_music_dialog_answer_uses_current_echo_mapping(user):
    hi = handler_input(v.FREE_MUSIC_INTENT, "Popmusik")
    hi.request_envelope.request.locale = "de-DE"

    async def prepare(player, query, kind, **kwargs):
        assert (player, query, kind) == ("echo-" + user, "Popmusik", "free")
        assert v.user_args() == {"user": user}
        assert kwargs["locale"] == "de-DE"
        return {"announcement": "Ich spiele die Playlist Pop Hits."}

    with (
        patch.object(
            v.device_mapping, "get_route", return_value=("echo-" + user, user)
        ),
        patch.object(v, "prepare_music", side_effect=prepare),
        patch.object(v.threading, "Thread") as thread,
    ):
        v.VoiceMusicHandler().handle(hi)
    hi.response_builder.speak.assert_called_once_with(
        "Ich spiele die Playlist Pop Hits."
    )
    thread.return_value.start.assert_called_once()


def test_de_model_has_noncolliding_music_dialog():
    path = Path(__file__).resolve().parents[1] / "app/models/de-DE.json"
    model = json.loads(path.read_text(encoding="utf-8"))["interactionModel"]
    intents = model["languageModel"]["intents"]
    intent = next(i for i in intents if i["name"] == v.FREE_MUSIC_INTENT)
    assert "wähle musik" in intent["samples"]
    assert intent["slots"][0]["samples"] == ["{query}"]
    for other in intents:
        if other is not intent:
            assert not set(other["samples"]).intersection(intent["samples"])
    dialog = next(
        i for i in model["dialog"]["intents"] if i["name"] == v.FREE_MUSIC_INTENT
    )
    assert dialog["slots"][0]["elicitationRequired"]
