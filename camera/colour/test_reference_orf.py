"""Optional reference camera check. Nothing is saved to disk or to a card."""

from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path

import numpy as np
import pytest

from chart import mosaic
from probes import targets


@pytest.mark.skipif("EPM2MOD" not in os.environ, reason="requires the pinned E-PM2 reference")
def test_finished_reference_orfs(tmp_path, monkeypatch):
    import rawpy
    from donor import inspect_donor
    from orf_strip import assemble, verify

    root = Path(os.environ["EPM2MOD"])
    codec = root / "experiments/2026-11-09-film-portra/orfcodec.py"
    assert sha256(codec.read_bytes()).hexdigest() == "8a83dce37c7bee829b47e65ff81eaec634e64e0144ae94ede9ab2964a4d4f6d3"
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path))
    monkeypatch.syspath_prepend(str(codec.parent))
    import orfcodec

    donor = (root / "emulator/testraw/PB130001.ORF").read_bytes()
    digest = "11ffbe414de2448fc2b8d408eb083a230188159d2613ef62e9aae685c08bcf77"
    assert sha256(donor).hexdigest() == digest
    report = inspect_donor(donor, "E-PM2")
    assert report["layout"] == dict(ifd=8, offsetEntry=106, countEntry=154, start=1458176,
                                    length=12174324, width=4640, height=3472, compression=1, bits=16)
    assert report["crop"] == [8, 8, 4608, 3456]
    assert report["black"] == [255] * 4 and report["white"] == 4095
    assert report["phase"] == "RGGB" and report["sha256"] == digest
    with rawpy.imread(BytesIO(donor)) as original:
        image = original.raw_image.astype(np.int32)
        assert image.shape == (3472, 4640)
        assert bytes(original.color_desc[j] for j in original.raw_pattern.flat) == b"RGGB"

    def render(sky):
        image[200:3272, 784:3856] = mosaic(targets(255, 4095, sky=sky), "RGGB", 192)
        finished = assemble(donor, digest, 106, 154, orfcodec.encode(image).tobytes())
        verify(finished, image)
        return sha256(finished).hexdigest()

    first = render(False)
    assert render(True) != first
    assert render(False) == first

    # Separate from the original A/B/A control. The larger chart must fit
    # without leaving a border of the previous probe in the sensor area.
    from markers import marked_targets
    tile = mosaic(marked_targets(255, 4095), "RGGB", 8)
    image[148:3324, 732:3908] = tile
    marked = assemble(donor, digest, 106, 154, orfcodec.encode(image).tobytes())
    verify(marked, image)
    assert sha256(marked).hexdigest() != first
