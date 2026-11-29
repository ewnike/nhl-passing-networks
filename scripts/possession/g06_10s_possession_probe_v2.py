#!/usr/bin/env python3
"""G06 P1 10-second possession pilot derived from user-supplied G03 notebook.

Original cells 6,8,10,12 copied unmodified below; adaptations are isolated
in the CLI below. No training and no changes to verified datasets.

WARNING: The supplied joblib checkpoint contains executable pickle; execute
only if you trust the teammate-supplied artifact. This script never reads G07.
"""

import sys
import hashlib
import json
from pathlib import Path
if "--preflight" not in sys.argv:

    import numpy as np
    from PIL import Image

    def box_iou_array(boxes,target):
        boxes=np.asarray(boxes,dtype=float).reshape(-1,4); target=np.asarray(target,dtype=float)
        low=np.maximum(boxes[:,:2],target[:2]); high=np.minimum(boxes[:,2:],target[2:])
        intersection=np.prod(np.maximum(high-low,0),axis=1)
        areas=np.prod(np.maximum(boxes[:,2:]-boxes[:,:2],0),axis=1); target_area=np.prod(np.maximum(target[2:]-target[:2],0))
        return intersection/np.maximum(areas+target_area-intersection,1e-12)

    def select_player_mask(result,target,size,allowed_classes, settings):
        width,height=size
        info=dict(mask_status="no_person",mask_note="",segmentation_confidence="",target_iou="",
                  runner_up_iou="",foreground_fraction="")
        if result.boxes is None or len(result.boxes)==0:
            info["mask_note"]="No segmentation detection"; return None,info
        classes=result.boxes.cls.cpu().numpy().astype(int); valid=np.flatnonzero(np.isin(classes,allowed_classes))
        if not len(valid): info["mask_note"]="No allowed person/player class"; return None,info
        if result.masks is None:
            info.update(mask_status="no_mask",mask_note="Detection had no instance mask"); return None,info
        boxes=result.boxes.xyxy.cpu().numpy(); scores=box_iou_array(boxes[valid],target)
        ranked=np.argsort(-scores,kind="stable"); best=int(valid[ranked[0]])
        top=float(scores[ranked[0]]); runner=float(scores[ranked[1]]) if len(ranked)>1 else 0.0
        info.update(target_iou=top,runner_up_iou=runner,segmentation_confidence=float(result.boxes.conf.cpu().numpy()[best]))
        if top<settings['min_target_iou']:
            info.update(mask_status="low_overlap",mask_note="Best segmentation box did not match the tracked player"); return None,info
        if len(ranked)>1 and top-runner<settings['min_iou_gap']:
            info.update(mask_status="ambiguous",mask_note="Multiple people matched the target box similarly"); return None,info
        masks=result.masks.data.cpu().numpy()
        if masks.ndim!=3 or masks.shape[1:]!=(height,width):
            raise ValueError(f"Unexpected mask shape {masks.shape}; expected instances × {height} × {width}")
        binary=(masks[best]>settings['mask_threshold']).astype(np.uint8)*255; fraction=float(np.mean(binary>0))
        info["foreground_fraction"]=fraction
        if not settings['min_area_fraction']<=fraction<=settings['max_area_fraction']:
            info.update(mask_status="area_rejected",mask_note="Mask foreground fraction was outside limits"); return None,info
        info.update(mask_status="accepted",mask_note="Automatic geometry checks passed; inspect the displayed pair")
        return Image.fromarray(binary,mode="L"),info


    ORIGINAL_TRACKER_SHA256 = 'e085280d60d8e9679965ccf7d75dcf948d18c5e8091269e97a79aec03624c53c'
    ORIGINAL_TRACKER_SOURCE = r'''#!/usr/bin/env python3

"""
Experiment 06 — Stage 6D3
Camera-Cut-Aware HockeyAI + BoT-SORT Tracking

Tracks player and goalie detections across 750 consecutive
G01 broadcast frames.

Creates independent tracking sessions at confirmed
camera-cut boundaries:

    Segment A: frames 0000–0132
    Segment B: frames 0133–0270
    Segment C: frames 0271–0749

Uses segment-qualified track identities to prevent
track-ID collisions across independent sessions.

Does not modify:
    Original source frames
    HockeyAI model weights
    Stage 6D2 baseline
    Previous experiment artifacts

Outputs:
    tracks.json
    track_observations.csv
    track_summary.csv
    tracking_metadata.json
    botsort_config.yaml
    annotated_frames/
"""

import csv
import json
import shutil
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import ultralytics
from ultralytics import YOLO

BASE = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G01")

MODEL = Path("local_artifacts/models/hockeyai/HockeyAI_model_weight.pt")

FRAMES = BASE / "frames/P1_experiment_06d_300_330"


OUTPUT = Path(
    "local_artifacts/hockeyai_test/"
    "swiss_nl_2026_finals/G01/"
    "experiment_06/stage_6d/camera_cut_aware_baseline"
)

FPS = 25.0
CONFIDENCE = 0.15
IMAGE_SIZE = 1280
DEVICE = "cpu"

TRACKED_CLASSES = [3, 4]

TRACKER = Path(ultralytics.__file__).parent / "cfg/trackers/botsort.yaml"

CAMERA_CUTS = [
    {
        "from_frame": 132,
        "to_frame": 133,
        "clip_time_seconds": 5.32,
        "video_time_seconds": 305.32,
        "transition": "wide_to_close",
    },
    {
        "from_frame": 270,
        "to_frame": 271,
        "clip_time_seconds": 10.84,
        "video_time_seconds": 310.84,
        "transition": "close_to_wide",
    },
]

SEGMENTS = [
    ("A", 0, 132),
    ("B", 133, 270),
    ("C", 271, 749),
]

SEGMENT_STARTS = {start: name for name, start, end in SEGMENTS}


def segment_for_frame(frame_index):
    for name, start, end in SEGMENTS:
        if start <= frame_index <= end:
            return name

    raise ValueError(f"Frame {frame_index} does not belong to a camera segment")


def write_csv(path, rows, fieldnames):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def main():

    if not MODEL.is_file():
        raise FileNotFoundError(MODEL)

    if not TRACKER.is_file():
        raise FileNotFoundError(TRACKER)

    frames = sorted(FRAMES.glob("frame_*.jpg"))

    if len(frames) != 750:
        raise RuntimeError(f"Expected 750 frames, found {len(frames)}")
    numbers = [int(path.stem.split("_")[-1]) for path in frames]

    if numbers != list(range(750)):
        raise RuntimeError("Frame sequence is incomplete or unordered")

    covered = [frame for _, start, end in SEGMENTS for frame in range(start, end + 1)]

    if covered != list(range(750)):
        raise RuntimeError("Camera segments do not cover all 750 frames exactly once")

    if OUTPUT.exists():
        raise FileExistsError(
            f"Output directory already exists: {OUTPUT}\n"
            "Use a new output directory for another run."
        )

    OUTPUT.mkdir(parents=True)
    annotated_dir = OUTPUT / "annotated_frames"
    annotated_dir.mkdir()

    shutil.copy2(
        TRACKER,
        OUTPUT / "botsort_config.yaml",
    )

    model = None

    frame_records = []
    observations = []
    tracks = defaultdict(list)

    start = time.perf_counter()

    print("\nEXPERIMENT 06 — STAGE 6D3")
    print("BoT-SORT CAMERA-CUT-AWARE TRACKING")
    print("-" * 65)

    for frame_index, frame_path in enumerate(frames):
        if frame_index in SEGMENT_STARTS:
            segment_name = SEGMENT_STARTS[frame_index]

            print(
                f"\nStarting independent tracking session "
                f"{segment_name} at frame {frame_index}"
            )

            model = YOLO(str(MODEL))

        camera_segment = segment_for_frame(frame_index)

        image = cv2.imread(str(frame_path))

        if image is None:
            raise RuntimeError(f"Cannot read {frame_path}")

        result = model.track(
            source=image,
            persist=True,
            tracker=str(TRACKER),
            classes=TRACKED_CLASSES,
            conf=CONFIDENCE,
            imgsz=IMAGE_SIZE,
            device=DEVICE,
            save=False,
            verbose=False,
        )[0]

        frame_detections = []

        boxes = result.boxes

        if boxes is not None and boxes.id is not None:
            for box in boxes:
                track_id = int(box.id.item())
                track_uid = f"{camera_segment}:{track_id}"
                class_id = int(box.cls.item())
                confidence = float(box.conf.item())

                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]

                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2

                observation = {
                    "frame": frame_path.name,
                    "frame_index": frame_index,
                    "time_seconds": frame_index / FPS,
                    "track_id": track_id,
                    "class_id": class_id,
                    "class_name": model.names[class_id],
                    "confidence": confidence,
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2,
                    "center_x": center_x,
                    "center_y": center_y,
                    "bottom_center_x": center_x,
                    "bottom_center_y": y2,
                    "camera_segment": camera_segment,
                    "local_track_id": track_id,
                    "track_uid": track_uid,
                }

                frame_detections.append(observation)
                observations.append(observation)
                tracks[track_uid].append(observation)

        frame_records.append(
            {
                "frame": frame_path.name,
                "frame_index": frame_index,
                "time_seconds": frame_index / FPS,
                "tracks": frame_detections,
            }
        )

        annotated = result.plot()

        output_path = annotated_dir / frame_path.name

        if not cv2.imwrite(str(output_path), annotated):
            raise RuntimeError(f"Cannot save {output_path}")

        print(
            # f"[{frame_index + 1:02d}/75] "
            f"[{frame_index + 1:03d}/{len(frames)}] "
            f"{frame_path.name}: "
            f"{len(frame_detections)} active observations"
        )

    elapsed = time.perf_counter() - start

    track_summaries = []

    for track_uid, items in sorted(tracks.items()):
        observed_frames = sorted({item["frame_index"] for item in items})

        first = observed_frames[0]
        last = observed_frames[-1]

        span = last - first + 1
        missing = span - len(observed_frames)

        classes = Counter(item["class_name"] for item in items)

        track_summaries.append(
            {
                "track_uid": track_uid,
                "camera_segment": items[0]["camera_segment"],
                "track_id": items[0]["track_id"],
                "local_track_id": items[0]["local_track_id"],
                "first_frame": first,
                "last_frame": last,
                "span_frames": span,
                "observed_frames": len(observed_frames),
                "missing_frames": missing,
                "coverage_ratio": len(observed_frames) / span,
                "classes": ",".join(sorted(classes)),
            }
        )

    OUTPUT.joinpath("tracks.json").write_text(
        json.dumps(frame_records, indent=2) + "\n"
    )

    write_csv(
        OUTPUT / "track_observations.csv",
        observations,
        [
            "camera_segment",
            "local_track_id",
            "track_uid",
            "frame",
            "frame_index",
            "time_seconds",
            "track_id",
            "class_id",
            "class_name",
            "confidence",
            "x1",
            "y1",
            "x2",
            "y2",
            "center_x",
            "center_y",
            "bottom_center_x",
            "bottom_center_y",
        ],
    )

    write_csv(
        OUTPUT / "track_summary.csv",
        track_summaries,
        [
            "track_uid",
            "camera_segment",
            "local_track_id",
            "track_id",
            "first_frame",
            "last_frame",
            "span_frames",
            "observed_frames",
            "missing_frames",
            "coverage_ratio",
            "classes",
        ],
    )

    metadata = {
        "experiment": "06",
        "stage": "6D3",
        "ultralytics_version": ultralytics.__version__,
        "model": str(MODEL),
        "tracker": "botsort",
        "tracker_config": "botsort_config.yaml",
        "tracked_classes": TRACKED_CLASSES,
        "confidence_threshold": CONFIDENCE,
        "image_size": IMAGE_SIZE,
        "fps": FPS,
        "device": DEVICE,
        "frames_processed": len(frames),
        "total_track_observations": len(observations),
        "unique_track_ids": len(tracks),
        "elapsed_seconds": elapsed,
        "camera_cuts": CAMERA_CUTS,
        "camera_cut_resets": True,
        "reset_method": "fresh_yolo_model_per_camera_segment",
        "camera_segments": [
            {
                "segment": name,
                "first_frame": start,
                "last_frame": end,
            }
            for name, start, end in SEGMENTS
        ],
        "track_identity_scope": "camera_segment",
        "source_video_start_seconds": 300.0,
        "source_video_end_seconds": 330.0,
    }

    OUTPUT.joinpath("tracking_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )

    print("\nEXPERIMENT 06 — STAGE 6D3 SUMMARY")
    print("-" * 65)

    print("Frames processed:", len(frames))
    print("Track observations:", len(observations))
    print("Unique track IDs:", len(tracks))
    print("Elapsed seconds:", f"{elapsed:.2f}")

    if track_summaries:
        print("\nLongest tracks:")

        longest = sorted(
            track_summaries,
            key=lambda row: row["observed_frames"],
            reverse=True,
        )[:10]

        for row in longest:
            print(
                f"Track {row['track_uid']:>6s}: "
                f"observed={row['observed_frames']:2d}, "
                f"span={row['span_frames']:2d}, "
                f"missing={row['missing_frames']:2d}, "
                f"coverage={row['coverage_ratio']:.3f}"
            )

    print("\nSaved:", OUTPUT)
    print("Original source frames unchanged.")
    print("Stage 6D3 detections unchanged.")


if __name__ == "__main__":
    main()
'''


    """Run original stage-6D3 tracking on a local video with explicit small adaptations."""
    from pathlib import Path
    import ast
    import hashlib
    import json
    import types


    def load_tracker_script(source):
        """Keep original file intact. Generalize its THREE numeric 750-frame checks."""
        if hashlib.sha256(source.encode()).hexdigest()!=ORIGINAL_TRACKER_SHA256:
            raise ValueError("Embedded original tracker source changed")
        tree=ast.parse(source)
        changes=[]
        class FrameCount(ast.NodeTransformer):
            def visit_FunctionDef(self,node):
                if node.name != "main": return node
                class Replace(ast.NodeTransformer):
                    def visit_Constant(self,n):
                        if n.value==750 and isinstance(n.value,int):
                            changes.append(n.lineno)
                            return ast.copy_location(ast.Name(id="EXPECTED_FRAME_COUNT",ctx=ast.Load()),n)
                        return n
                return Replace().visit(node)
        tree=ast.fix_missing_locations(FrameCount().visit(tree))
        if len(changes)!=3: raise ValueError(f"Original tracker source changed: expected 3 frame-count literals; got {changes}")
        module=types.ModuleType("original_stage6d3")
        exec(compile(tree,"<embedded original GitHub tracker>","exec"),module.__dict__)
        return module,dict(original_sha256=hashlib.sha256(source.encode()).hexdigest(),
                           numeric_frame_count_changes=changes)


    def run_tracking(video,output,start_s=450.,end_s=510.,model_path=None,cut_source_seconds=(),device="cpu"):
        """Original model.track(), observation schema, plots and output writer retained."""
        import cv2
        video=Path(video).expanduser().resolve(); output=Path(output).resolve()
        if not video.is_file(): raise FileNotFoundError(video)
        if model_path is None: raise ValueError("Set HOCKEYAI_WEIGHTS in Section 1")
        model_path=Path(model_path)
        if not model_path.is_file(): raise FileNotFoundError(model_path)
        if output.exists(): raise FileExistsError("Choose a new tracking output: "+str(output))
        cap=cv2.VideoCapture(str(video))
        try:
            fps=cap.get(cv2.CAP_PROP_FPS); total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if not cap.isOpened() or fps<=0: raise ValueError("Cannot decode video")
            stop=total/fps if end_s is None else end_s
            if not 0<=start_s<stop<=total/fps+.01: raise ValueError("Range outside source video")
            first=int(round(start_s*fps)); last=min(total,int(round(stop*fps)))
            actual_start=first/fps
            frames=output.parent/(output.name+"_source_frames")
            frames.mkdir(parents=True,exist_ok=False)
            cap.set(cv2.CAP_PROP_POS_FRAMES,first)
            for index in range(last-first):
                ok,image=cap.read()
                if not ok: raise RuntimeError(f"Video decode failed at {first+index}")
                if not cv2.imwrite(str(frames/f"frame_{index:04d}.jpg"),image): raise RuntimeError("Frame write failed")
        finally: cap.release()
        module,audit=load_tracker_script(ORIGINAL_TRACKER_SOURCE)
        cuts=sorted({int(round((s-actual_start)*fps)) for s in cut_source_seconds if actual_start<s<last/fps})
        boundaries=[0,*cuts,last-first]
        module.MODEL=model_path; module.FRAMES=frames; module.OUTPUT=output
        module.FPS=fps; module.DEVICE=device; module.EXPECTED_FRAME_COUNT=last-first
        module.SEGMENTS=[(f"S{i:03d}",a,b-1) for i,(a,b) in enumerate(zip(boundaries,boundaries[1:]))]
        module.SEGMENT_STARTS={a:name for name,a,b in module.SEGMENTS}
        module.CAMERA_CUTS=[dict(from_frame=c-1,to_frame=c,clip_time_seconds=c/fps,
            video_time_seconds=actual_start+c/fps,transition="user_supplied") for c in cuts]
        # Original G01 hard-coded 300/330 metadata is corrected explicitly after main().
        module.main()
        metadata_path=output/"tracking_metadata.json"
        metadata=json.loads(metadata_path.read_text())
        metadata.update(source_video=str(video),source_video_start_seconds=actual_start,
            source_video_end_seconds=last/fps,cut_boundaries_verified=bool(cuts),
            camera_cut_note="User-supplied cuts only; manually review camera changes before identity analysis.")
        metadata_path.write_text(json.dumps(metadata,indent=2))
        audit.update(runtime_overrides=["MODEL","FRAMES","OUTPUT","FPS","DEVICE","EXPECTED_FRAME_COUNT",
            "SEGMENTS","SEGMENT_STARTS","CAMERA_CUTS"],metadata_corrections=["source_video_start_seconds","source_video_end_seconds"],
            source_video=str(video),frames=str(frames),fps=fps,source_start_s=actual_start)
        (output/"integration_changes.json").write_text(json.dumps(audit,indent=2))
        return dict(tracking_csv=output/"track_observations.csv",frames=frames,fps=fps,source_start_s=actual_start)


    """Additive HockeyAI/BoT-SORT -> binary silhouette -> ConvNeXt -> RBF SVM adapter.

    No training or feedback writes. All implementation is included in this notebook.
    """
    from pathlib import Path
    import hashlib
    import json
    import math
    import importlib.metadata
    import numpy as np
    import pandas as pd
    from PIL import Image, ImageOps
    import joblib

    LABELS = ["no_puck", "stand_puck", "moving_puck"]


    def sha_file(path):
        h = hashlib.sha256()
        with Path(path).open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()


    def stable_hash(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


    def resolve_frame(rows, threshold=.65, margin=.15):
        """Return zero or one owner. Missing masks are unknown, never no_puck."""
        if not 0 <= threshold <= 1 or not 0 <= margin <= 1:
            raise ValueError("threshold and margin must be in [0,1]")
        usable = [r for r in rows if r.get("mask_status") == "accepted"]
        usable.sort(key=lambda r: (-r["possession_probability"], str(r["track_uid"])))
        if not usable:
            return dict(owner_track_uid="", owner_state="", decision="unknown", score=None)
        best = usable[0]
        second = usable[1]["possession_probability"] if len(usable) > 1 else 0.
        score = best["possession_probability"]
        incomplete = len(usable) != len(rows)
        if score < threshold:
            decision = "unknown" if incomplete else "no_owner"
        elif score - second < margin:
            decision = "ambiguous"
        elif incomplete:
            decision = "unknown"  # A rejected player's probability is unavailable.
        else:
            return dict(owner_track_uid=best["track_uid"], owner_state=best["possession_state"],
                        decision="owner", score=score)
        return dict(owner_track_uid="", owner_state="", decision=decision, score=score)


    class PossessionClassifier:
        def __init__(self, data_root, model_path=None, segmentation_weights=None, device="cpu"):
            import tensorflow as tf
            from ultralytics import YOLO
            self.select_mask = select_player_mask
            self.root = Path(data_root).expanduser().resolve()
            self.model_path = Path(model_path) if model_path else self.root / "models/current_classifiers.joblib"
            self.bundle = joblib.load(self.model_path)
            if list(self.bundle["class_labels"]) != LABELS:
                raise ValueError("Expected the notebook's three class labels in their original order")
            self.model = self.bundle["models"]["RBF SVM"]  # Explicitly select SVM, not preferred_model.
            clf = self.model.steps[-1][1] if hasattr(self.model, "steps") else self.model
            from sklearn.svm import SVC
            if not isinstance(clf, SVC) or clf.kernel != "rbf" or not clf.probability:
                raise ValueError("Expected fitted RBF SVC with probability=True")
            settings = self.bundle["settings"]
            self.size = int(settings["feature_input_size"])
            self.dim = int(settings["feature_dim"])
            extractor_path = self.root / "models/convnext_tiny_feature_extractor.keras"
            signature = stable_hash(dict(architecture="ConvNeXtTiny", weights="ImageNet",
                weights_sha256=sha_file(extractor_path), input_size=self.size, feature_dim=self.dim,
                preprocessing="binary 0/255; black NEAREST pad; RGB repeat; embedded ConvNeXt preprocessing", training=False))
            if signature != self.bundle["feature_signature"]:
                raise ValueError("ConvNeXt bytes/preprocessing do not match this classifier checkpoint")
            self.signature = signature
            self.extractor = tf.keras.models.load_model(extractor_path, compile=False)
            self.extractor.trainable = False
            if tuple(self.extractor.output_shape[1:]) != (self.dim,):
                raise ValueError("Unexpected feature dimension")
            self.seg_settings = json.loads((self.root / "models/segmentation_settings.json").read_text())
            weights = Path(segmentation_weights) if segmentation_weights else self.root / "models/yolo11s-seg.pt"
            if sha_file(weights) != self.seg_settings["weights_sha256"]:
                raise ValueError("Segmentation weights differ from saved notebook settings")
            self.segmenter = YOLO(str(weights))
            if self.segmenter.task != "segment":
                raise ValueError("Expected YOLO segmentation weights")
            self.device = device
            self.provenance = dict(model_path=str(self.model_path.resolve()), model_sha256=sha_file(self.model_path),
                feature_signature=signature, segmentation_settings=self.seg_settings,
                sklearn=importlib.metadata.version("scikit-learn"), ultralytics=importlib.metadata.version("ultralytics"))

        def classify_frame(self, frame_bgr, observations, output, batch_size=8):
            """All tracked players from ONE frame. Cropping matches training notebook."""
            output = Path(output)
            for folder in ["color", "silhouette", "features"]:
                (output / folder).mkdir(parents=True, exist_ok=True)
            items = []
            height, width = frame_bgr.shape[:2]
            for obs in observations:
                x1, y1, x2, y2 = (float(obs[k]) for k in ["x1", "y1", "x2", "y2"])
                if not np.isfinite([x1,y1,x2,y2]).all() or x2 <= x1 or y2 <= y1:
                    raise ValueError("Invalid tracking box")
                dx, dy = (x2-x1)*.25, (y2-y1)*.25
                left, top = max(0,int(x1-dx)), max(0,int(y1-dy))
                right, bottom = min(width,math.ceil(x2+dx)), min(height,math.ceil(y2+dy))
                crop = frame_bgr[top:bottom,left:right].copy()
                row = {**obs, "mask_status":"invalid_crop", "silhouette_path":"", "color_path":""}
                item = dict(row=row, crop=crop, target=[x1-left,y1-top,x2-left,y2-top])
                if min(crop.shape[:2], default=0) >= 24:
                    key = stable_hash(dict(observation=obs, pixels=hashlib.sha256(crop.tobytes()).hexdigest(),
                        segmentation=self.seg_settings))[:32]
                    color_path = output / "color" / (key + ".png")
                    if not color_path.exists(): Image.fromarray(crop[:,:,::-1]).save(color_path)
                    row["color_path"] = str(color_path.resolve())
                    item["key"] = key
                items.append(item)
            pending = [item for item in items if "key" in item]
            for start in range(0,len(pending),batch_size):
                batch = pending[start:start+batch_size]
                results = self.segmenter.predict([b["crop"] for b in batch],
                    imgsz=self.seg_settings["imgsz"], conf=self.seg_settings["confidence"],
                    classes=self.seg_settings["classes"], retina_masks=True, device=self.device, verbose=False)
                if len(results) != len(batch): raise RuntimeError("YOLO result count differs from crop count")
                for item,result in zip(batch,results):
                    h,w = item["crop"].shape[:2]
                    mask,info = self.select_mask(result,item["target"],(w,h),self.seg_settings["classes"],self.seg_settings)
                    item["row"].update(info)
                    if mask is not None:
                        path=output/"silhouette"/(item["key"]+".png")
                        if not path.exists(): mask.save(path)
                        item["row"]["silhouette_path"]=str(path.resolve())
            accepted = [i["row"] for i in items if i["row"]["mask_status"]=="accepted"]
            if accepted:
                features=[None]*len(accepted); missing=[]; tensors=[]; destinations=[]
                for i,row in enumerate(accepted):
                    path=Path(row["silhouette_path"]); digest=sha_file(path)
                    # Read the original cache when available; only write new experiment cache.
                    old=self.root/"feature_cache"/self.signature[:20]/(digest+".npy")
                    new=output/"features"/(self.signature[:20]+"_"+digest+".npy")
                    cached=old if old.is_file() else new
                    if cached.is_file(): value=np.load(cached,allow_pickle=False)
                    else:
                        with Image.open(path) as image:
                            pixels=np.asarray(image)
                            if image.mode!="L" or not set(np.unique(pixels)).issubset({0,255}):
                                raise ValueError("Non-binary silhouette")
                            image=ImageOps.pad(image,(self.size,self.size),method=Image.Resampling.NEAREST,color=0).convert("RGB")
                            tensor=np.asarray(image,dtype=np.float32)
                        missing.append(i); tensors.append(tensor); destinations.append(new)
                        continue
                    if value.shape!=(self.dim,) or not np.isfinite(value).all(): raise ValueError("Invalid features")
                    features[i]=value
                for start in range(0,len(missing),batch_size):
                    values=self.extractor(np.stack(tensors[start:start+batch_size]),training=False).numpy().astype(np.float32)
                    for i,value,path in zip(missing[start:start+batch_size],values,destinations[start:start+batch_size]):
                        if value.shape!=(self.dim,) or not np.isfinite(value).all(): raise ValueError("Invalid features")
                        np.save(path,value,allow_pickle=False); features[i]=value
                X=np.stack(features)
                predicted=self.model.predict(X)
                probability=self.model.predict_proba(X)
                order=[list(self.model.classes_).index(label) for label in LABELS]
                probability=probability[:,order]
                for row,label,prob in zip(accepted,predicted,probability):
                    row.update(raw_label=str(label), **dict(zip(["p_"+v for v in LABELS],map(float,prob))))
                    row["possession_probability"]=float(prob[1]+prob[2])
                    row["possession_state"]=LABELS[1+int(prob[2]>prob[1])]
            return [item["row"] for item in items]


    def classify_tracking_csv(classifier, tracking_csv, frames_dir, output, threshold=.65, margin=.15,
                              sample_interval_s=.2, fps=25., source_start_s=0., batch_size=8):
        """Read the project's unmodified stage-6D3 CSV and frame directory."""
        import cv2
        from tqdm.auto import tqdm
        output=Path(output).resolve()
        output.mkdir(parents=True,exist_ok=False)  # Each inference experiment gets a new directory.
        table=pd.read_csv(tracking_csv,keep_default_na=False)
        required={"frame_index","track_uid","frame","x1","y1","x2","y2"}
        if not required.issubset(table): raise ValueError(f"Missing columns: {required-set(table)}")
        if table.duplicated(["frame_index","track_uid"]).any(): raise ValueError("Duplicate player/frame observations")
        if fps<=0 or sample_interval_s<=0 or batch_size<1: raise ValueError("Invalid sampling or batch size")
        paths=sorted(Path(frames_dir).glob("frame_*.jpg"))
        indices={int(p.stem.rsplit('_',1)[1]):p for p in paths}
        if not indices: raise ValueError("No frame_*.jpg files")
        if set(table.frame_index.astype(int))-set(indices): raise ValueError("Tracking CSV refers to missing source frames")
        selected=sorted({min(max(indices),int(round(t*fps))) for t in np.arange(0,(max(indices)+1)/fps,sample_interval_s)})
        all_rows=[]; frames=[]
        groups={int(k):g for k,g in table.groupby("frame_index")}
        for index in tqdm(selected,desc="Possession silhouettes + RBF SVM"):
            if index not in indices: raise ValueError(f"Missing sampled frame {index}")
            image=cv2.imread(str(indices[index]))
            if image is None: raise ValueError(f"Unreadable frame {indices[index]}")
            obs=groups[index].to_dict("records") if index in groups else []
            rows=classifier.classify_frame(image,obs,output,batch_size)
            decision=resolve_frame(rows,threshold,margin)
            for row in rows:
                row["source_s"]=source_start_s+index/fps
                row["is_owner"] = decision["decision"]=="owner" and row["track_uid"]==decision["owner_track_uid"]
                row["constrained_label"] = (decision["owner_state"] if row["is_owner"] else
                    "no_puck" if decision["decision"] in {"owner","no_owner"} and row["mask_status"]=="accepted" else "unknown")
            frames.append(dict(frame_index=index,source_s=source_start_s+index/fps,players=len(rows),**decision))
            all_rows.extend(rows)
            # Once per sampled frame, never rewrite the training feedback CSV.
            pd.DataFrame(all_rows).to_csv(output/"player_possession.csv",index=False)
            pd.DataFrame(frames).to_csv(output/"frame_possession.csv",index=False)
        metadata={**classifier.provenance,"threshold":threshold,"margin":margin,"fps":fps,
            "source_start_s":source_start_s,"sample_interval_s":sample_interval_s,
            "tracking_csv":str(Path(tracking_csv).resolve()),"frames_dir":str(Path(frames_dir).resolve()),
            "sampling_note":"No interpolation between samples; owner IDs are camera-segment track IDs, not jersey identities."}
        (output/"inference_metadata.json").write_text(json.dumps(metadata,indent=2,default=str))
        (output/"complete.json").write_text(json.dumps({"frames":len(frames),"players":len(all_rows)}))
        return pd.DataFrame(all_rows),pd.DataFrame(frames)




# --------------------------------------------------------------
# ADDITIVE G06 pilot runner (original notebook cells above unchanged)
# --------------------------------------------------------------
import argparse
import csv
import sys
import zipfile
import shutil
import uuid
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError

REPO_ROOT = Path(__file__).resolve().parents[2]
G06_VIDEO = REPO_ROOT / 'local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4'
G06_HOCKEYAI = REPO_ROOT / 'local_artifacts/models/hockeyai/HockeyAI_model_weight.pt'
DEFAULT_SOURCE_ZIP = Path.home() / 'Downloads/RBF_SVM_Notebook_And_Files.zip'
PROBE_ROOT = REPO_ROOT / 'local_artifacts/possession_probe_G06_P1_v2'
MODEL_FILES = (
    'convnext_tiny_feature_extractor.keras',
    'current_classifiers.joblib',
    'yolo11s-seg.pt',
    'segmentation_settings.json',
)


def package_version(package):
    try:
        return version(package)
    except PackageNotFoundError:
        return 'MISSING'


def check_prereqs(archive):
    """No imports of pretrained checkpoints. No model execution or writes."""
    print('G06 POSSESSION PROBE — READ-ONLY PREFLIGHT')
    print('Mac Python:', sys.version.split()[0], 'executable:', sys.executable)
    print('Video:', G06_VIDEO, 'FOUND' if G06_VIDEO.is_file() else 'MISSING')
    print('Detector:', G06_HOCKEYAI, 'FOUND' if G06_HOCKEYAI.is_file() else 'MISSING')
    print('Model source ZIP:', archive, 'FOUND' if archive.is_file() else 'MISSING')
    if archive.is_file():
        with zipfile.ZipFile(archive) as z:
            names=set(z.namelist())
            for name in MODEL_FILES:
                print('Artifact:', name, 'FOUND' if name in names else 'MISSING')
            if 'convnext_tiny_feature_extractor.keras' in names:
                from io import BytesIO
                with zipfile.ZipFile(BytesIO(z.read('convnext_tiny_feature_extractor.keras'))) as k:
                    print('Saved Keras metadata:', json.loads(k.read('metadata.json')))
            if 'segmentation_settings.json' in names:
                print('Saved segmentation config:', json.loads(z.read('segmentation_settings.json')))
    for p in ('tensorflow','keras','keras-nightly','scikit-learn','ultralytics','opencv-python','joblib','pandas','numpy','Pillow','tqdm','matplotlib'):
        print('Package:', p, package_version(p))
    print('No model or dataset opened; no files written.')


def stage_models(archive):
    """Extract only four named files, exclusively into a new experiment data folder.

    If an exact file already exists, require identical SHA256. Never overwrite.
    """
    if not archive.is_file():
        raise FileNotFoundError(archive)
    dest = PROBE_ROOT / 'models'
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for name in MODEL_FILES:
            if name not in z.namelist():
                raise FileNotFoundError(f'Missing expected ZIP member: {name}')
        # Stage only the four expected basenames: no ZIP path traversal.
        for name in MODEL_FILES:
            out = dest / name
            digest=hashlib.sha256()
            with z.open(name) as inp:
                if out.exists():
                    with out.open('rb') as old:
                        for part in iter(lambda: old.read(1024*1024),b''):
                            digest.update(part)
                    previous=digest.hexdigest()
                    digest=hashlib.sha256()
                    with z.open(name) as inp2:
                        for part in iter(lambda: inp2.read(1024*1024),b''):
                            digest.update(part)
                    if previous != digest.hexdigest():
                        raise FileExistsError(f'Existing artifact differs: {out}; refusing overwrite')
                    print('Verified already-staged artifact:',name,previous)
                    continue
                tmp=dest / (name+'.'+uuid.uuid4().hex+'.part')
                try:
                    with tmp.open('xb') as f:
                        for part in iter(lambda: inp.read(1024*1024),b''):
                            f.write(part);digest.update(part)
                    tmp.rename(out)
                    print('Staged:',name, 'SHA256', digest.hexdigest())
                finally:
                    if tmp.exists(): tmp.unlink()
    # Match segmentation model checksum to saved segmentation configuration.
    settings=json.loads((dest/'segmentation_settings.json').read_text())
    if sha_file(dest/'yolo11s-seg.pt') != settings['weights_sha256']:
        raise ValueError('Segmentation weights SHA256 does not match supplied settings.')
    return PROBE_ROOT


def write_review_and_summary(frames,players,tracking,output,start_s,end_s):
    """Results are candidate labels only; empty human_ground_truth fields."""
    output=Path(output)
    p=output/'possession'/'frame_possession.csv'
    if not p.is_file():
        raise FileNotFoundError(p)
    target=output/'possession'/'review_template.csv'
    if target.exists():
        raise FileExistsError(target)
    cols=['source_s','frame_index','decision','owner_track_uid','owner_state','score',
          'reviewed_owner_track_uid','reviewed_possession_team','review_status','review_notes']
    with target.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
        for r in frames.to_dict('records'):
            w.writerow({**{c:r.get(c,'') for c in cols},'review_status':'unreviewed'})
    decisions=frames['decision'].value_counts().to_dict() if len(frames) else {}
    print('\nG06 P1 — 10-SECOND POSSESSION CANDIDATE SUMMARY')
    print('Source MP4 time window:',start_s,'to',end_s)
    print('Sampled frames:',len(frames),'tracked player/frame observations:',len(players))
    for k in ('owner','no_owner','unknown','ambiguous'):
        print(k+':',int(decisions.get(k,0)))
    print('Unique tracking IDs:',players['track_uid'].nunique() if len(players) else 0)
    print('Review template:',target)
    track_summary=Path(tracking['tracking_csv']).parent/'track_summary.csv'
    print('Tracking summary for follow-player experiment:',track_summary)
    print('NOT an accuracy result: human puck-possession labels have not been collected.')
    print('A track_uid is NOT an SIHF player ID; a track change is NOT proof of a pass.')


def run_probe(archive,start_s,end_s):
    if not (0<=start_s<end_s and end_s-start_s<=10.001):
        raise ValueError('Pilot range must be no longer than 10 seconds')
    # Fail before any staging, video decoding, or output creation if source is not exact.
    actual_tracker_sha = hashlib.sha256(ORIGINAL_TRACKER_SOURCE.encode()).hexdigest()
    if actual_tracker_sha != ORIGINAL_TRACKER_SHA256:
        raise RuntimeError(f'Original tracker integrity failed: expected {ORIGINAL_TRACKER_SHA256}; got {actual_tracker_sha}')
    print('ORIGINAL TRACKER SOURCE SHA256: PASS', actual_tracker_sha)
    if not G06_VIDEO.is_file() or not G06_HOCKEYAI.is_file():
        raise FileNotFoundError('Missing the verified G06 video or HockeyAI model weights')
    if 'nhl_possession_probe_venv' not in sys.executable:
        raise RuntimeError('Run with ~/Documents/nhl_possession_probe_venv/bin/python (never the FiftyOne or passing venv).')
    if package_version('scikit-learn')!='1.9.1':
        raise RuntimeError('Saved SVM requires scikit-learn==1.9.1; installed '+package_version('scikit-learn'))
    if package_version('keras-nightly')!='3.16.0.dev2026102704':
        raise RuntimeError('Saved ConvNeXt uses keras-nightly==3.16.0.dev2026102704; installed '+package_version('keras-nightly'))
    for p in ('tensorflow','ultralytics','opencv-python','joblib','pandas','numpy','Pillow','tqdm'):
        if package_version(p)=='MISSING':
            raise RuntimeError('Missing dependency: '+p)
    stage_models(archive)
    # Stage completed. Only the user-supplied joblib is deserialized below.
    from ultralytics import YOLO
    import tensorflow as tf
    print('Runtime TensorFlow:', tf.__version__, 'sklearn:',package_version('scikit-learn'), 'Keras saved: nightly 2026102704')
    output=PROBE_ROOT/'runs'/('run_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6])
    # No overwritten or reused test results.
    output.parent.mkdir(parents=True,exist_ok=True)
    tracking=run_tracking(G06_VIDEO, output/'tracking',start_s,end_s,G06_HOCKEYAI,(),device='cpu')
    classifier=PossessionClassifier(PROBE_ROOT,PROBE_ROOT/'models/current_classifiers.joblib',PROBE_ROOT/'models/yolo11s-seg.pt',device='cpu')
    players,frames=classify_tracking_csv(classifier,tracking['tracking_csv'],tracking['frames'],output/'possession',
        threshold=0.2,margin=0.15,sample_interval_s=0.2,fps=tracking['fps'],source_start_s=tracking['source_start_s'],batch_size=8)
    write_review_and_summary(frames,players,tracking,output,start_s,end_s)
    (output/'g06_probe_settings.json').write_text(json.dumps({
        'game':'G06','period':1,'source_start_s':start_s,'source_end_s':end_s,
        'manual_live_review':'not established by script',
        'possession_threshold':0.2,'winner_margin':0.15,
        'inference_kind':'unvalidated candidate possession, not passing events',
        'source_zip':str(archive), 'source_video':str(G06_VIDEO)},indent=2))
    print('\nSTATUS: INFERENCE COMPLETE — VIDEO REVIEW STILL REQUIRED')
    print('Saved run:',output)


def main_g06():
    ap=argparse.ArgumentParser(description='G06 P1 10-second possession candidate experiment')
    ap.add_argument('--preflight',action='store_true',help='only inspect filenames, metadata and package versions')
    ap.add_argument('--run',action='store_true',help='run the model, writing a versioned isolated output')
    ap.add_argument('--verify-source',action='store_true',help='read-only integrity audit of embedded tracker source')
    ap.add_argument('--zip',type=Path,default=DEFAULT_SOURCE_ZIP,help='teammate ZIP source, default ~/Downloads/...')
    ap.add_argument('--start',type=float,default=3.,help='MP4 video seconds, not game clock')
    ap.add_argument('--end',type=float,default=13.,help='MP4 video seconds, not game clock')
    args=ap.parse_args()
    if sum((args.preflight,args.run,args.verify_source)) != 1:
        ap.error('Specify exactly one of --preflight, --verify-source, or --run')
    if args.verify_source:
        digest=hashlib.sha256(ORIGINAL_TRACKER_SOURCE.encode()).hexdigest()
        if digest != ORIGINAL_TRACKER_SHA256:
            raise RuntimeError(f'Embedded tracker mismatch: {digest} != {ORIGINAL_TRACKER_SHA256}')
        tree=ast.parse(ORIGINAL_TRACKER_SOURCE)
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        n750=sum(isinstance(n,ast.Constant) and type(n.value) is int and n.value==750 for n in ast.walk(main))
        if n750 != 3: raise RuntimeError(f'Expected exactly 3 frame-count substitutions, found {n750}')
        print('TRACKER SOURCE VERIFICATION: PASS')
        print('Original notebook tracker SHA256:', digest)
        print('AST frame-count adaptation points:', n750)
        print('No files written; no model loaded.')
    elif args.preflight:
        check_prereqs(args.zip)
    else:
        run_probe(args.zip,args.start,args.end)

if __name__ == '__main__':
    main_g06()
