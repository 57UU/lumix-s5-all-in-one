"""Generate offline AF replay cases from the local validation set and SD models."""
import hashlib
import json
import struct
from pathlib import Path

import numpy as np
import torch
import train_s5_cdnn_v5 as model


@torch.inference_mode()
def main():
    torch.set_num_threads(4)
    records = json.loads(Path("work/cdnn_dataset.nosync/index_val_coco.json").read_text())[:64]
    images = torch.from_numpy(np.stack([model.load_gray_384x256(r["path"]) for r in records])[:, None])
    cases = {}
    for path in sorted(Path("dist/S5_AF").glob("*.BIN")):
        raw = path.read_bytes()
        assert len(raw) == 4194304 and raw[:4] == b"CDNN"
        _, meta = model.parse_conv_meta(raw)
        anchors = model.build_anchors(*[list(struct.unpack_from("<5f", raw, off)) for off in (0x33B1E0, 0x33B200)])
        net = model.FullPVANetV5(raw, meta, reinit_cls=False).eval()
        frames = []
        for chunk in images.split(16):
            logits, offsets = net(chunk, use_qat=True)
            probs = [x.reshape(-1, 2, 25, 16, 24).softmax(1)[:, 1].numpy() for x in logits]
            assert torch.isfinite(offsets).all() and all(np.isfinite(x).all() for x in probs)
            for i, delta in enumerate(offsets.numpy()):
                groups = [[], [], [], []]
                for cls, scores in enumerate(probs, 1):
                    boxes, conf = model.decode_proposals(scores[i], delta, anchors, score_thresh=0.33)
                    for box, score in zip(boxes, conf):
                        groups[(0, 1, 2, 3, 2, 3)[cls-1]].append([float(score), cls, *map(round, box.tolist())])
                frames.append([sorted(g, reverse=True)[:10] for g in groups])
        cases[path.stem] = dict(sha256=hashlib.sha256(raw).hexdigest(), frames=frames)
        print(path.stem, len(frames), sum(any(g and g[0][0] >= .45 for g in f) for f in frames), flush=True)
    output = Path("work/af_predictions.json")
    output.write_text(json.dumps(cases))


if __name__ == "__main__":
    main()
