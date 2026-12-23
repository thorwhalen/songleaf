"""The datasets kind resolves through a store: local by default, S3 by configuration."""

import os

import pytest

from songleaf import datasets
from songleaf.datasets import S3Location, dataset_path, datasets_store, s3_location


def test_local_is_the_default(tmp_path, monkeypatch):
    monkeypatch.delenv(datasets.DATASETS_URI_ENVVAR, raising=False)
    monkeypatch.setenv("SONGLEAF_DATA_DIR", str(tmp_path))
    (tmp_path / "datasets" / "c").mkdir(parents=True)
    (tmp_path / "datasets" / "c" / "f.txt").write_bytes(b"hi")
    assert datasets_store()["c/f.txt"] == b"hi"
    assert dataset_path("c/f.txt") == str(tmp_path / "datasets" / "c" / "f.txt")


def test_data_dir_wins_over_s3(tmp_path, monkeypatch):
    monkeypatch.setenv(datasets.DATASETS_URI_ENVVAR, "s3://b/p")
    monkeypatch.setenv("SONGLEAF_DATA_DIR", str(tmp_path))
    with pytest.warns(UserWarning):
        assert s3_location() is None


def test_bad_uri():
    with pytest.raises(ValueError):
        s3_location({datasets.DATASETS_URI_ENVVAR: "http://b/p"})


class _Client:
    """A boto3 client stand-in holding one object."""

    class exceptions:
        class ClientError(Exception):
            response = {"Error": {"Code": "404"}}

    def __init__(self, objects):
        self.objects, self.downloads = objects, 0

    def head_object(self, *, Bucket, Key):
        if Key not in self.objects:
            raise self.exceptions.ClientError()
        return {"ContentLength": len(self.objects[Key])}

    def download_file(self, bucket, key, dest):
        self.downloads += 1
        with open(dest, "wb") as f:
            f.write(self.objects[key])


def test_s3_path_is_cached_and_refetched_on_size_change(tmp_path, monkeypatch):
    client = _Client({"pre/c/f.bin": b"abc"})

    class _Store:
        pass

    _Store.client = client
    monkeypatch.setattr(datasets, "datasets_store", lambda **kw: _Store)
    monkeypatch.setenv(datasets.CACHE_DIR_ENVVAR, str(tmp_path))
    loc = S3Location("b", "pre/")
    path = dataset_path("c/f.bin", location=loc)
    assert open(path, "rb").read() == b"abc"
    dataset_path("c/f.bin", location=loc)
    assert client.downloads == 1
    client.objects["pre/c/f.bin"] = b"abcdef"
    dataset_path("c/f.bin", location=loc)
    assert open(path, "rb").read() == b"abcdef"
    assert not os.path.exists(dataset_path("c/missing", location=loc))


def test_unreachable_s3_serves_the_cache_or_raises(tmp_path, monkeypatch):
    class _Down(_Client):
        def head_object(self, **kw):
            raise ConnectionError("down")

    class _Store:
        client = _Down({})

    monkeypatch.setattr(datasets, "datasets_store", lambda **kw: _Store)
    monkeypatch.setenv(datasets.CACHE_DIR_ENVVAR, str(tmp_path))
    loc = S3Location("b", "pre/")
    with pytest.raises(ConnectionError):
        dataset_path("c/f.bin", location=loc)
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "f.bin").write_bytes(b"x")
    assert dataset_path("c/f.bin", location=loc) == str(tmp_path / "c" / "f.bin")


def _botocore_errors():
    exceptions = pytest.importorskip("botocore.exceptions")
    return {
        "no network": exceptions.EndpointConnectionError(endpoint_url="https://s3.example"),
        "no credentials": exceptions.NoCredentialsError(),
        "no profile": exceptions.ProfileNotFound(profile="reader"),
    }


@pytest.mark.parametrize("why", ["no network", "no credentials", "no profile"])
@pytest.mark.parametrize("where", ["client", "request"])
def test_the_cache_is_used_when_the_s3_library_cannot_ask(
    tmp_path, monkeypatch, caplog, why, where
):
    error = _botocore_errors()[why]

    class _Refusing(_Client):
        def head_object(self, **kw):
            raise error

    class _Store:
        @property
        def client(self):
            if where == "client":
                raise error
            return _Refusing({})

    monkeypatch.setattr(datasets, "datasets_store", lambda **kw: _Store())
    monkeypatch.setenv(datasets.CACHE_DIR_ENVVAR, str(tmp_path))
    loc = S3Location("b", "pre/")
    with pytest.raises(type(error)):
        dataset_path("c/f.bin", location=loc)
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "f.bin").write_bytes(b"x")
    for _ in range(2):  # said each time
        caplog.clear()
        assert dataset_path("c/f.bin", location=loc) == str(tmp_path / "c" / "f.bin")
        assert "cached copy" in caplog.text and str(error) in caplog.text


def test_a_bucket_that_is_no_name_is_an_error_also_with_a_cached_copy(tmp_path, monkeypatch):
    exceptions = pytest.importorskip("botocore.exceptions")

    class _Strict(_Client):
        def head_object(self, **kw):
            raise exceptions.ParamValidationError(report="Invalid bucket name")

    monkeypatch.setattr(datasets, "datasets_store", lambda **kw: type("S", (), {"client": _Strict({})}))
    monkeypatch.setenv(datasets.CACHE_DIR_ENVVAR, str(tmp_path))
    (tmp_path / "f.bin").write_bytes(b"x")
    with pytest.raises(exceptions.ParamValidationError):
        dataset_path("f.bin", location=S3Location("a bucket", ""))


def test_the_log_says_when_only_the_cached_copy_is_left(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(datasets, "datasets_store", lambda **kw: type("S", (), {"client": _Client({})}))
    monkeypatch.setenv(datasets.CACHE_DIR_ENVVAR, str(tmp_path))
    loc = S3Location("b", "elsewhere/")
    assert dataset_path("f.bin", location=loc) == str(tmp_path / "f.bin") and not caplog.text
    (tmp_path / "f.bin").write_bytes(b"x")
    assert dataset_path("f.bin", location=loc) == str(tmp_path / "f.bin")
    assert "only the cached copy" in caplog.text
