import os
import unittest
from toksearch_mast import setup_environment


# Keys that setup_environment may write for the mast device and generic keys
# that could bleed across tests if not isolated.
_MAST_KEYS = (
    "MAST_ZARR_BASE_URL",
    "MAST_ZARR_PROTOCOL",
    "MAST_ZARR_ENDPOINT",
    "MAST_ZARR_FILE_NAME_FORMAT",
    "MAST_CATALOG_URL",
    "MAST_CATALOG_SHOTS_PATH",
    "MAST_CATALOG_SIGNALS_PATH",
)
_NS_KEYS = tuple("FDP_DEV_MAST_" + k for k in _MAST_KEYS)
_GENERIC_KEYS = (
    "BEARER_TOKEN",
    "XRDCP_ALLOW_HTTP",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OMP_NUM_THREADS",
    "FDP_DEFAULT_DEVICE",
)


class TestSetupEnvironmentMastContract(unittest.TestCase):
    """Catalog → env → signal contract: setup_environment('mast') populates
    exactly the env vars that MastSignal/list_shots consume, and does NOT set
    XRootD or auth vars appropriate only for Pelican-backed devices."""

    def setUp(self):
        # Save and clear all keys we intend to assert on so that stale values
        # from earlier tests cannot produce false positives or false negatives.
        self._saved = {}
        for k in _MAST_KEYS + _NS_KEYS + _GENERIC_KEYS:
            self._saved[k] = os.environ.pop(k, None)

    def tearDown(self):
        # Restore original values (or remove keys that were absent).
        for k, v in self._saved.items():
            if v is not None:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)

    def test_setup_environment_populates_mast_contract(self):
        # The mast settings must reach the names MastSignal reads, whichever
        # device is the default (FDP_DEV_MAST_<VAR> or the plain name).
        from toksearch_mast.signal.mast import _mast_env
        setup_environment()
        assert _mast_env("MAST_ZARR_BASE_URL") == "s3://mast/level2/shots"
        assert _mast_env("MAST_ZARR_PROTOCOL") == "s3"
        assert _mast_env("MAST_ZARR_ENDPOINT") == "https://s3.echo.stfc.ac.uk"
        assert _mast_env("MAST_CATALOG_URL") == "https://mastapp.site"
        # Public device: no token, no XRootD plumbing.
        # (Plain names belong to the default device, which may be another
        # one when d3d is installed, so check mast's own namespace.)
        assert "FDP_DEV_MAST_BEARER_TOKEN" not in os.environ
        assert "FDP_DEV_MAST_XRDCP_ALLOW_HTTP" not in os.environ
        if os.environ.get("FDP_DEFAULT_DEVICE") in (None, "mast"):
            assert "BEARER_TOKEN" not in os.environ
            assert "XRDCP_ALLOW_HTTP" not in os.environ


from unittest import mock


class TestNamespacedEnv(unittest.TestCase):
    def test_namespaced_value_wins_over_raw(self):
        from toksearch_mast.signal.mast import _mast_env
        env = {"FDP_DEV_MAST_MAST_ZARR_BASE_URL": "s3://ns",
               "MAST_ZARR_BASE_URL": "s3://raw"}
        with mock.patch.dict("os.environ", env, clear=True):
            self.assertEqual(_mast_env("MAST_ZARR_BASE_URL"), "s3://ns")

    def test_raw_is_the_fallback(self):
        from toksearch_mast.signal.mast import _mast_env
        with mock.patch.dict("os.environ", {"MAST_ZARR_PROTOCOL": "s3"},
                             clear=True):
            self.assertEqual(_mast_env("MAST_ZARR_PROTOCOL"), "s3")
            self.assertEqual(_mast_env("MAST_ZARR_ENDPOINT", "d"), "d")

    def test_required_lookup_reads_the_namespace(self):
        from toksearch_mast.signal.mast import _require_mast_env
        with mock.patch.dict("os.environ",
                             {"FDP_DEV_MAST_MAST_CATALOG_URL": "https://x"},
                             clear=True):
            self.assertEqual(_require_mast_env("MAST_CATALOG_URL"),
                             "https://x")

    def test_signal_built_from_the_namespace_only(self):
        from toksearch_mast import MastSignal
        env = {"FDP_DEV_MAST_MAST_ZARR_BASE_URL": "s3://mast/level2/shots",
               "FDP_DEV_MAST_MAST_ZARR_PROTOCOL": "s3",
               "FDP_DEV_MAST_MAST_ZARR_ENDPOINT": "https://s3.echo.stfc.ac.uk"}
        with mock.patch.dict("os.environ", env, clear=True):
            MastSignal("summary/ip")


class TestSetupEnvironmentShim(unittest.TestCase):
    """The shim must not make mast the process-wide default device."""

    def test_no_device_forced_when_none_given(self):
        from toksearch_mast import setup_environment as shim
        with mock.patch("fdp.setup_environment") as se:
            shim()
        se.assert_called_once_with()

    def test_explicit_device_passes_through(self):
        from toksearch_mast import setup_environment as shim
        with mock.patch("fdp.setup_environment") as se:
            shim(device="mast")
        se.assert_called_once_with(device="mast")
