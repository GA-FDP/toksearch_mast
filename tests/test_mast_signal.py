import os
from unittest import mock
import pytest
from toksearch_mast import MastSignal


def _env(**over):
    base = {
        "MAST_ZARR_BASE_URL": "s3://mast/level2/shots",
        "MAST_ZARR_PROTOCOL": "s3",
        "MAST_ZARR_ENDPOINT": "https://s3.echo.stfc.ac.uk",
        "MAST_ZARR_FILE_NAME_FORMAT": "{shot}.zarr",
    }
    base.update(over)
    return base


def test_constructs_zarrsignal_from_env():
    with mock.patch.dict(os.environ, _env(), clear=False):
        with mock.patch(
            "toksearch_mast.signal.mast._make_fs", return_value="FS"
        ) as mk:
            sig = MastSignal("summary/ip")
    assert sig.path == "s3://mast/level2/shots"
    assert sig.treepath == "summary/ip"
    assert sig.file_name_format == "{shot}.zarr"
    assert tuple(sig.dims) == ("times",)
    assert sig.fs == "FS"
    mk.assert_called_once_with("s3", "https://s3.echo.stfc.ac.uk")


def test_explicit_overrides_win():
    # Explicit protocol="https" and base_url override the env values.
    # endpoint=None falls through the `or` in MastSignal.__init__ to the
    # env var by design, so _make_fs receives the env endpoint, not None.
    with mock.patch.dict(os.environ, _env(), clear=False):
        with mock.patch(
            "toksearch_mast.signal.mast._make_fs", return_value="FS"
        ) as mk:
            MastSignal("thomson/te", dims=("times", "radius"),
                       base_url="s3://other/path", protocol="https",
                       endpoint=None)
    mk.assert_called_once_with("https", "https://s3.echo.stfc.ac.uk")


def test_multidim_dims_passthrough():
    with mock.patch.dict(os.environ, _env(), clear=False):
        with mock.patch(
            "toksearch_mast.signal.mast._make_fs", return_value="FS"
        ):
            sig = MastSignal("thomson/te", dims=("times", "radius"))
    assert tuple(sig.dims) == ("times", "radius")


def test_times_to_ms_helper_converts_and_sets_units():
    import numpy as np
    from toksearch_mast.signal.mast import _times_to_ms
    res = {"times": np.array([0.0, 0.1, 0.2]),
           "units": {"data": "A", "times": "s"}}
    _times_to_ms(res)
    assert list(res["times"]) == [0.0, 100.0, 200.0]
    assert res["units"]["times"] == "ms"


def test_times_to_ms_noop_without_times_key():
    from toksearch_mast.signal.mast import _times_to_ms
    res = {"data": [1, 2, 3]}
    _times_to_ms(res)  # no 'times' key → no error, no change
    assert "times" not in res


def test_missing_env_raises_actionable_error():
    # No MAST_ZARR_BASE_URL and no explicit base_url: actionable error,
    # not a bare KeyError.
    with mock.patch.dict(os.environ, {}, clear=True):
        with pytest.raises(RuntimeError) as exc:
            MastSignal("summary/ip")
    msg = str(exc.value)
    assert "setup_environment" in msg
    assert "MAST_ZARR_BASE_URL" in msg


def test_time_in_ms_flag_stored():
    with mock.patch.dict(os.environ, _env(), clear=False):
        with mock.patch(
            "toksearch_mast.signal.mast._make_fs", return_value="FS"
        ):
            default = MastSignal("summary/ip")
            opted_out = MastSignal("summary/ip", time_in_ms=False)
    assert default.time_in_ms is True
    assert opted_out.time_in_ms is False


def test_mast_classes_are_bound_to_mast():
    from toksearch_mast.signal.imas import MastImasSignal
    assert MastSignal.device == "mast"
    assert MastImasSignal.device == "mast"


def test_a_pipeline_of_mast_signals_reads_mast_under_a_d3d_default():
    from toksearch import Pipeline
    env = dict(_env(), FDP_DEFAULT_DEVICE="d3d",
               FDP_DEV_MAST_MAST_ZARR_BASE_URL="s3://mast/level2/shots")
    with mock.patch.dict(os.environ, env, clear=False):
        with mock.patch("toksearch_mast.signal.mast._make_fs", return_value="FS"):
            pipe = Pipeline([30421])
            pipe.fetch("ip", MastSignal("summary/ip"))
            assert pipe._settings.device == "mast"
