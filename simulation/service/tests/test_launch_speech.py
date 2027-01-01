"""The Kaggle job that holds the recogniser (D-431): it is given the server whole and never the token itself."""
import ast
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "kaggle"))
import launch_speech  # noqa: E402


def test_the_job_holds_the_server_and_only_the_digest_of_the_token():
    source = launch_speech.job_source("a-secret-token")
    ast.parse(source)
    assert "a-secret-token" not in source and hashlib.sha256(b"a-secret-token").hexdigest() in source
    assert repr(launch_speech.SERVER.read_text(encoding="utf-8")) in source
    assert "@" + "SERVER@" not in source and "@" + "TOKEN_SHA256@" not in source


def test_the_recogniser_is_served_in_eight_bits():
    """Owner, D-442. The job names no other precision, so the server's own default is what runs."""
    from service.app.speech_server import COMPUTE_TYPE
    source = launch_speech.job_source("t", "Hami23/hamnawa-ears-urdu-v4")
    assert COMPUTE_TYPE == "int8_float16" and "'--compute-type'" not in source and '"--compute-type",' not in source.split("server = subprocess", 1)[1]
    assert '"--quantization", "int8_float16"' in source


def test_only_a_model_in_the_transformers_format_is_converted():
    for model, converted in (("large-v3-turbo", False), ("Systran/faster-whisper-large-v3", False), ("Hami23/hamnawa-ears-urdu-v4", True)):
        source = launch_speech.job_source("t", model)
        assert f"model = {model!r}" in source and f"if {converted}:" in source


def test_the_live_voice_is_served_only_when_asked_for_and_only_from_files_of_the_known_digest():
    from live_backend.launch_live_qwen4 import KEPT_SHA256
    plain, voiced = launch_speech.job_source("t"), launch_speech.job_source("t", voice=True)
    ast.parse(voiced)
    assert "if False:\n    try: speaking, why = start_voice()" in plain and "if True:\n    try: speaking, why = start_voice()" in voiced
    assert KEPT_SHA256 in voiced and launch_speech.VOICE_SHA256 in voiced and "@KEPT" not in voiced and "@VOICE" not in voiced
    assert '"127.0.0.1", "--port", "8092"' in voiced   # the model itself is never reachable from outside
