import os
import queue
from unittest.mock import MagicMock, patch

import httpx
import numpy as np
import pytest

from aider.voice import SoundDeviceError, Voice


# Mock the entire sounddevice module
@pytest.fixture
def mock_sounddevice():
    mock_sd = MagicMock()
    mock_sd.query_devices.return_value = [
        {"name": "test_device", "max_input_channels": 2},
        {"name": "another_device", "max_input_channels": 1},
    ]
    with patch.dict("sys.modules", {"sounddevice": mock_sd}):
        yield mock_sd


@pytest.fixture
def mock_soundfile():
    with patch("aider.voice.sf") as mock_sf:
        yield mock_sf


def test_voice_init_default_device(mock_sounddevice):
    voice = Voice()
    assert voice.device_id is None
    assert voice.audio_format == "wav"
    assert voice.sd == mock_sounddevice


def test_voice_init_specific_device(mock_sounddevice):
    voice = Voice(device_name="test_device")
    assert voice.device_id == 0
    assert voice.sd == mock_sounddevice


def test_voice_init_invalid_device(mock_sounddevice):
    with pytest.raises(ValueError) as exc:
        Voice(device_name="nonexistent_device")
    assert "Device" in str(exc.value)
    assert "not found" in str(exc.value)


def test_voice_init_invalid_format():
    with patch("aider.voice.sf", MagicMock()):  # Need to mock sf to avoid SoundDeviceError
        with pytest.raises(ValueError) as exc:
            Voice(audio_format="invalid")
        assert "Unsupported audio format" in str(exc.value)


def test_callback_processing():
    with patch("aider.voice.sf", MagicMock()):  # Need to mock sf to avoid SoundDeviceError
        voice = Voice()
        voice.q = queue.Queue()

        # Test with silence (low amplitude)
        test_data = np.zeros((1000, 1))
        voice.callback(test_data, None, None, None)
        assert voice.pct == 0.5  # When range is too small (<=0.001), pct is set to 0.5

        # Test with loud signal (high amplitude)
        test_data = np.ones((1000, 1))
        voice.callback(test_data, None, None, None)
        assert voice.pct > 0.9

        # Verify data is queued
        assert not voice.q.empty()


def test_get_prompt():
    with patch("aider.voice.sf", MagicMock()):  # Need to mock sf to avoid SoundDeviceError
        voice = Voice()
        voice.start_time = os.times().elapsed
        voice.pct = 0.5  # 50% volume level

        prompt = voice.get_prompt()
        assert "Recording" in prompt
        assert "sec" in prompt
        assert "█" in prompt  # Should contain some filled blocks
        assert "░" in prompt  # Should contain some empty blocks


def test_record_and_transcribe_keyboard_interrupt():
    with patch("aider.voice.sf", MagicMock()):
        voice = Voice()
        with patch.object(voice, "raw_record_and_transcribe", side_effect=KeyboardInterrupt()):
            result = voice.record_and_transcribe()
            assert result is None


def test_record_and_transcribe_device_error():
    with patch("aider.voice.sf", MagicMock()):
        voice = Voice()
        with patch.object(
            voice, "raw_record_and_transcribe", side_effect=SoundDeviceError("Test error")
        ):
            result = voice.record_and_transcribe()
            assert result is None


def test_voice_uses_separate_endpoint_after_clone(monkeypatch):
    from aider.args import get_parser
    from aider.commands import Commands

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    args = get_parser([], None).parse_args(
        ["--voice-api-base", "http://127.0.0.1:8000/v1", "--voice-model", "sensevoice"]
    )
    io = MagicMock()
    cmd = Commands(
        io, None, voice_language="auto", voice_input_device="test", voice_format="mp3", args=args
    )
    with patch("aider.commands.voice.Voice") as factory:
        factory.return_value.record_and_transcribe.return_value = "hello"
        cmd.clone().cmd_voice("")
        factory.assert_called_once_with(
            audio_format="mp3",
            device_name="test",
            api_base="http://127.0.0.1:8000/v1",
            model="sensevoice",
        )
        factory.return_value.record_and_transcribe.assert_called_once_with(None, language=None)
    assert io.placeholder == "hello"
    io.tool_error.assert_not_called()


def test_voice_still_requires_key_by_default(monkeypatch):
    from aider.commands import Commands

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    io = MagicMock()
    with patch("aider.commands.voice.Voice") as factory:
        Commands(io, None).cmd_voice("")
        factory.assert_not_called()
    io.tool_error.assert_called_once()


def test_default_transcription_uses_existing_provider(mock_sounddevice, mock_soundfile):
    fh = MagicMock()
    with patch("aider.voice.litellm") as provider:
        provider.transcription.return_value.text = "hello"
        assert Voice().transcribe(fh, "prompt", "en") == "hello"
        provider.transcription.assert_called_once_with(
            model="whisper-1", file=fh, prompt="prompt", language="en"
        )


@pytest.mark.parametrize("language,text", [(None, ""), ("zh", "你好")])
def test_voice_endpoint_is_independent(
    mock_sounddevice, mock_soundfile, monkeypatch, language, text
):
    monkeypatch.setenv("OPENAI_API_KEY", "chat-only")
    monkeypatch.setenv("OPENAI_API_BASE", "https://chat.example.com/v1")
    fh = MagicMock()
    voice = Voice(api_base="http://127.0.0.1:8000/v1/", model="sensevoice")
    with patch("aider.voice.httpx.post") as post, patch("aider.voice.litellm") as provider:
        post.return_value.json.return_value = {"text": text}
        assert voice.transcribe(fh, "private prompt", language) == text
        provider.transcription.assert_not_called()
        data = {"model": "sensevoice", "response_format": "json"}
        if language:
            data["language"] = language
        post.assert_called_once_with(
            httpx.URL("http://127.0.0.1:8000/v1/audio/transcriptions"),
            files={"file": fh},
            data=data,
            timeout=120,
            trust_env=False,
            follow_redirects=False,
        )
    assert os.environ["OPENAI_API_KEY"] == "chat-only"
    assert os.environ["OPENAI_API_BASE"] == "https://chat.example.com/v1"


@pytest.mark.parametrize("status,payload", [(307, {}), (400, {}), (200, {}), (200, {"text": 1})])
def test_voice_endpoint_does_not_fall_back(mock_sounddevice, mock_soundfile, status, payload):
    base = "http://127.0.0.1:8000/v1"
    with patch("aider.voice.httpx.post") as post, patch("aider.voice.litellm") as provider:
        request = httpx.Request("POST", base)
        post.return_value = httpx.Response(status, json=payload, request=request)
        with pytest.raises(httpx.HTTPStatusError if status != 200 else ValueError):
            Voice(api_base=base).transcribe(MagicMock())
        provider.transcription.assert_not_called()
