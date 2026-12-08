"""Check the evaluator wheel's archive boundary against the ordinary kernel wheel."""

import sys
from email.parser import BytesParser
from zipfile import ZipFile


def entries(wheel):
    """The wheel's metadata directory and every file outside it."""
    files = [f for f in wheel.namelist() if not f.endswith("/")]
    assert len(files) == len(set(files)), "duplicate wheel members"
    dist, = {f.split("/")[0] for f in files if f.split("/")[0].endswith(".dist-info")}
    return dist, {f for f in files if not f.startswith(dist + "/")}


def metadata(wheel, path):
    return BytesParser().parsebytes(wheel.read(path))


def check(evaluator, kernel):
    """Catch a missing, changed, or extra payload. The ordinary wheel exercises the rejection."""
    kernel_dist, kernel_files = entries(kernel)
    code = {f for f in kernel_files if f.startswith("game_model/")}
    assert code and "game_model/meanings.json" in code
    assert any(f.startswith("frc_design_kernel/") for f in kernel_files), "ordinary wheel lacks frc_design_kernel"
    assert not any(f.startswith("game_model_seasons/") for f in kernel_files), "ordinary wheel must not bundle seasons"
    dist, public_files = entries(evaluator)
    assert public_files == code, "the evaluator payload must contain only the kernel's game_model files"
    assert all(evaluator.read(f) == kernel.read(f) for f in code), "changed game_model file"
    expected_info = {"METADATA", "WHEEL", "top_level.txt", "RECORD", "licenses/LICENSE"}
    assert {f[len(dist) + 1:] for f in evaluator.namelist() if f.startswith(dist + "/")
            and not f.endswith("/")} == expected_info
    assert evaluator.read(dist + "/licenses/LICENSE") == kernel.read(kernel_dist + "/licenses/LICENSE")
    info = metadata(evaluator, dist + "/METADATA")
    original = metadata(kernel, kernel_dist + "/METADATA")
    assert info["Name"] == "game-model-evaluator"
    for key in ("Version", "Requires-Python", "License-Expression", "License-File"):
        assert info[key] == original[key] and info[key], key
    assert info["Requires-Dist"] is None
    wheel = metadata(evaluator, dist + "/WHEEL")
    assert wheel["Root-Is-Purelib"] == "true" and wheel["Tag"] == "py3-none-any"


if __name__ == "__main__":
    with ZipFile(sys.argv[1]) as evaluator, ZipFile(sys.argv[2]) as kernel:
        try:
            check(kernel, kernel)
        except AssertionError as error:
            assert "evaluator payload" in str(error), error
        else:
            raise AssertionError("the ordinary wheel passed the evaluator archive check")
        check(evaluator, kernel)
