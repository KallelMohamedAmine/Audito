"""doctor.recommend: profile choice from hardware (no Ollama or GPU needed)."""
from preaudit.doctor import recommend


def test_big_gpu_gets_council_plus():
    assert recommend(24.0, 32.0, []) == "council+"


def test_8gb_gpu_gets_standard():
    assert recommend(8.0, 16.0, []) == "standard"


def test_small_gpu_stays_lite_even_with_9b_pulled():
    # measured: 9B on a 4 GB GPU runs 73% on CPU, far slower than the 4B
    assert recommend(4.0, 24.0, ["qwen3.5:9b", "qwen3.5:4b"]) == "lite"


def test_cpu_only_with_ram_and_9b_gets_standard():
    assert recommend(None, 32.0, ["qwen3.5:9b"]) == "standard"


def test_cpu_only_low_ram_gets_lite():
    assert recommend(None, 8.0, ["qwen3.5:9b"]) == "lite"
