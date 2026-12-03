#!/usr/bin/env python3
"""Build a traceable G06 P1 Bertschy activity timeline from saved evidence.

Run from repository root:
  python scripts/capstone/g06_p1_bertschy_activity_evidence_v1.py preflight
  python scripts/capstone/g06_p1_bertschy_activity_evidence_v1.py run

No detector/Re-ID inference, no model change, no G07 images.
Never overwrite original files or existing output.
"""
import argparse
import csv
import hashlib
import json
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "local_artifacts/reid/g06_track6_continuity_audit_v1"
TRACK = ROOT / ("local_artifacts/possession_probe_G06_P1_v2/runs/"
                "run_20261127T022325Z_a3deec/tracking")
PILOT = ROOT / "data/pilots/G06_P1"
PASS = PILOT / "passing_piece05_provisional_2026-11-29"
OUTPUT = ROOT / "local_artifacts/capstone/G06_P1_FRI22_activity_evidence_v1"
FILES = {
    "human": AUDIT/"track6_human_verification_v1.json",
    "audit_summary": AUDIT/"audit_summary.json",
    "frame_audit": AUDIT/"track6_frame_audit.csv",
    "tracking": TRACK/"track_observations.csv",
    "metadata": TRACK/"tracking_metadata.json",
    "lineups": PILOT/"G06_P1_candidate_matchup_intervals_v3.csv",
    "sync": PILOT/"G06_P1_synchronization_anchors_v3.csv",
    "checkpoints": PASS/"G06_P1_lineup_checkpoints_piece05_v1.csv",
    "passes": PASS/"G06_P1_passing_events_v1_PREVIEW_PIECES01_02_03A_03B_04_05.csv",
}
VIDEO = AUDIT/"track6_full_300frames_review.mp4"
PLAYER_ID = "150352"
UID = "S000:6"
FPS = 30

def check(ok, message):
    if not ok:
        raise SystemExit("STOP: " + str(message))

def rel(path):
    return str(path.relative_to(ROOT))

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def csv_read(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return list(reader), set(reader.fieldnames or [])

def mmss(text):
    parts = text.strip().split(":")
    check(len(parts)==2 and parts[0].isdigit(), "Bad clock: "+str(text))
    v = float(parts[0])*60+float(parts[1])
    check(0 <= float(parts[1]) < 60, "Clock seconds invalid")
    return v

def elapsed(clock):
    value=1200-mmss(clock)
    check(0 <= value <= 1200, "Clock outside P1")
    return value

def formatted_clock(t):
    left=1200-int(t)
    return f"{left//60:02d}:{left%60:02d}"

def require_columns(fields, keys, label):
    check(set(keys).issubset(fields),label+" missing "+str(set(keys)-fields))

def preflight():
    check(Path.cwd().resolve()==ROOT, "Run from repository root")
    check(not OUTPUT.exists(), "Existing output must not be overwritten: "+str(OUTPUT))
    for name,p in FILES.items():
        check(p.is_file(), "Missing "+name+": "+str(p))
    check(VIDEO.is_file(), "Missing annotated review video")
    human=json.loads(FILES["human"].read_text())
    old=json.loads(FILES["audit_summary"].read_text())
    meta=json.loads(FILES["metadata"].read_text())
    check(human["track_uid"]==UID and str(human["sihf_player_id"])==PLAYER_ID
          and human["identity_status"]=="human_verified_visual_continuity"
          and human["mp4_interval_seconds"]==[3,13]
          and human["observed_frames"]==298 and human["total_frames"]==300
          and human["missing_frame_indices"]==[122,182],
          "Human verification no longer matches verified 10-second interval")
    check(old["track_uid"]==UID and old["observed_frames"]==298,
          "Historical tracking summary changed")
    check(abs(float(meta["source_video_start_seconds"])-3)<.01
          and abs(float(meta["source_video_end_seconds"])-13)<.01
          and abs(float(meta["fps"])-FPS)<.01, "Original tracking video timebase changed")
    audit,head=csv_read(FILES["frame_audit"])
    require_columns(head,["frame_index","source_video_s","target_visible",
                          "x1","y1","x2","y2"],"frame audit")
    raw,head=csv_read(FILES["tracking"])
    require_columns(head,["frame_index","track_uid","time_seconds","frame",
                          "confidence","class_name","x1","y1","x2","y2"],"tracking")
    target={}
    for row in raw:
        if row["track_uid"]!=UID: continue
        i=int(row["frame_index"])
        check(0<=i<300 and i not in target,"Duplicate/invalid target frame")
        check(row["frame"]==f"frame_{i:04d}.jpg","Original frame name mismatch")
        check(abs(float(row["time_seconds"])-i/FPS)<.02,
              "Original tracking times not clip-local")
        target[i]=row
    check(len(audit)==300 and len(target)==298
          and sorted(set(range(300))-set(target))==[122,182],
          "Frame counts or missing frames differ")
    for i,row in enumerate(audit):
        check(int(row["frame_index"])==i,"Frame audit order mismatch")
        check(abs(float(row["source_video_s"])-(3+i/FPS))<.004,
              "Source video time mismatch")
        check((row["target_visible"]=="yes")==(i in target),
              "Detection mismatch between source tracking and audit")
        if i in target:
            for k in ("x1","y1","x2","y2"):
                check(abs(float(row[k])-float(target[i][k]))<.12,
                      "Box disagreement at frame "+str(i))
    lineups,head=csv_read(FILES["lineups"])
    require_columns(head,["start_elapsed_sec","end_elapsed_sec",
                          "start_game_clock","end_game_clock",
                          "FRI_forward_jerseys","status"],"lineups")
    by_sec={}
    for rownum,row in enumerate(lineups,start=2):
        start,end=int(row["start_elapsed_sec"]),int(row["end_elapsed_sec"])
        check(0<=start<end<=180,"Lineup interval outside first 180 seconds")
        check(abs(elapsed(row["start_game_clock"])-start)<.01
              and abs(elapsed(row["end_game_clock"])-end)<.01,
              "Lineup timebase inconsistent")
        for t in range(start,end):
            check(t not in by_sec,"Overlapping manual lineup times")
            by_sec[t]=(rownum,row)
    check(set(by_sec)==set(range(180)),"Manual lineup incomplete")
    check(all("#22" in by_sec[i][1]["FRI_forward_jerseys"].split()
              for i in range(28)),"Bertschy opening lineup interval changed")
    anchors,head=csv_read(FILES["sync"])
    require_columns(head,["event","game_clock","game_elapsed_sec",
                          "video_clock","video_sec","evidence","notes"],"sync")
    lookup={r["event"]:r for r in anchors}
    for event,expected_t,expected_film in (("opening_faceoff",0,3),
                                            ("first_whistle",151,154)):
        check(event in lookup and
              abs(float(lookup[event]["game_elapsed_sec"])-expected_t)<.01 and
              abs(float(lookup[event]["video_sec"])-expected_film)<.01,
              "Verified opening source anchors differ")
    checkpoints,head=csv_read(FILES["checkpoints"])
    require_columns(head,["game_clock_mmss","film_clock_mmss_as_narrated",
                          "review_status","checkpoint_type"],"checkpoints")
    check(len(checkpoints)==12 and
          all(x["review_status"]=="human_narrated_needs_video_confirmation"
              for x in checkpoints),"Later checkpoint status changed")
    passes,head=csv_read(FILES["passes"])
    require_columns(head,["event_id","game_clock_release_mmss",
                          "film_release_time_mmss","clock_alignment_status"],"passing notes")
    paired=[(n,r) for n,r in enumerate(passes,start=2)
            if r["game_clock_release_mmss"].strip()
            and r["film_release_time_mmss"].strip()]
    check(len(passes)==172 and len(paired)==5,"Expected 5 provisional pass-time pairs")
    for r in checkpoints:
        elapsed(r["game_clock_mmss"])
        mmss(r["film_clock_mmss_as_narrated"])
    for _,r in paired:
        elapsed(r["game_clock_release_mmss"])
        mmss(r["film_release_time_mmss"])
    print("PASS — FRI #22 EVIDENCE PREFLIGHT (READ ONLY)")
    print("  Human-verified S000:6 clip: 300 frames / 298 detections / gaps [122,182]")
    print("  Manual candidate lineups: 180 game-clock seconds")
    print("  Opening source anchors: video 00:03 / 20:00 to 02:34 / 17:29")
    print("  Later UNVERIFIED timing references: 12 lineup + 5 passing-note pairs")
    print("  Output available:",rel(OUTPUT))
    print("  No G07 access, no model run, no original file modification")
    return locals()

def write_csv(path,rows):
    check(bool(rows),"Refusing empty CSV")
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def build(data):
    rows=[]
    for i in range(300):
        o=data["target"].get(i)
        rows.append({
            "game":"G06","period":"P1","player_sihf_id":PLAYER_ID,
            "reviewed_track_uid":UID,"clip_frame_index":i,
            "source_frame_file":f"frame_{i:04d}.jpg",
            "local_clip_seconds":f"{i/FPS:.6f}",
            "source_video_seconds":f"{3+i/FPS:.6f}",
            "game_elapsed_seconds":f"{i/FPS:.6f}",
            "game_clock_remaining_seconds":f"{1200-i/FPS:.6f}",
            "detection_present":"yes" if o else "no",
            "identity_evidence":"human_reviewed_continuous_track" if o else "gap_no_box",
            "on_ice_evidence":"direct_observation" if o else "not_directly_observed",
            "detector_class":o["class_name"] if o else "",
            "detector_confidence":o["confidence"] if o else "",
            **{k:o[k] if o else "" for k in ("x1","y1","x2","y2")},
            "original_tracking_csv":rel(FILES["tracking"]),
            "human_verification_record":rel(FILES["human"]),
            "time_alignment":"verified_opening_live_play_anchors",
        })
    bins=Counter(i//30 for i in range(300) if i in data["target"])
    summary=[]
    for sec in range(180):
        source_row,context=data["by_sec"][sec]
        uncertain="incomplete" in context["status"] or "do_not_score" in context["status"]
        listed="#22" in context["FRI_forward_jerseys"].split()
        status=("unknown_lineup_incomplete" if uncertain
                else "manual_candidate_listed" if listed
                else "not_listed_not_verified_off_ice")
        summary.append({
            "game":"G06","period":"P1","player_sihf_id":PLAYER_ID,
            "elapsed_second_start":sec,
            "game_clock_start":formatted_clock(sec),
            "game_clock_end":formatted_clock(sec+1),
            "manual_lineup_status":context["status"],
            "bertschy_manual_lineup_state":status,
            "source_lineup_csv_row":source_row,
            "verified_video_overlap":"yes" if sec<10 else "no",
            "target_boxes_in_second":bins.get(sec,0) if sec<10 else "",
            "missing_target_boxes_in_second":30-bins.get(sec,0) if sec<10 else "",
            "film_time_source_seconds":f"{3+sec:.3f}" if sec<151 else "",
            "film_time_status":("opening_live_segment_anchored"
                                if sec<151 else "not_mapped_after_stoppage"),
            "rink_geometry":"not_validated_for_player",
        })
    times=[]
    for i,r in enumerate(data["anchors"],start=2):
        times.append({
            "type":"source_sync_record","source_csv_row":i,
            "source_file":rel(FILES["sync"]),"event_id":r["event"],
            "game_clock":r["game_clock"],"film_clock":r["video_clock"],
            "game_elapsed_seconds":r["game_elapsed_sec"],
            "film_seconds":r["video_sec"],
            "review_status":("researcher_observed_anchor" if r["evidence"]=="observed"
                             else "other_unconfirmed_or_target"),
            "notes":r["notes"],
        })
    for i,r in enumerate(data["checkpoints"],start=2):
        times.append({
            "type":"narrated_lineup_time_pair","source_csv_row":i,
            "source_file":rel(FILES["checkpoints"]),
            "event_id":f"lineup_{i-1}",
            "game_clock":r["game_clock_mmss"],
            "film_clock":r["film_clock_mmss_as_narrated"],
            "game_elapsed_seconds":f"{elapsed(r['game_clock_mmss']):.3f}",
            "film_seconds":f"{mmss(r['film_clock_mmss_as_narrated']):.3f}",
            "review_status":r["review_status"],
            "notes":r["checkpoint_type"],
        })
    for i,r in data["paired"]:
        times.append({
            "type":"narrated_pass_candidate_time_pair_ONLY",
            "source_csv_row":i,"source_file":rel(FILES["passes"]),
            "event_id":r["event_id"],
            "game_clock":r["game_clock_release_mmss"],
            "film_clock":r["film_release_time_mmss"],
            "game_elapsed_seconds":f"{elapsed(r['game_clock_release_mmss']):.3f}",
            "film_seconds":f"{mmss(r['film_release_time_mmss']):.3f}",
            "review_status":"not_video_verified",
            "notes":r["clock_alignment_status"],
        })
    check(sum(int(r["target_boxes_in_second"] or 0) for r in summary)==298,
          "Output frame aggregation differs")
    return rows,summary,times

def make_plot(summary,frames,destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(13,4.1))
    for r in summary:
        t=int(r["elapsed_second_start"])
        state=r["bertschy_manual_lineup_state"]
        if state=="manual_candidate_listed":
            color="#7dac8c" if t<151 else "#bad4c4"
        elif state=="unknown_lineup_incomplete":
            color="#eac16b"
        else:
            color="#c9cdd4"
        ax.broken_barh([(t,1)],(1.1,.44),facecolors=color,linewidth=0)
    ax.broken_barh([(0,10)],(.3,.40),facecolors="#3176be")
    for r in frames:
        if r["detection_present"]=="no":
            t=float(r["local_clip_seconds"])
            ax.vlines(t,.23,.79,colors="#bc4141",linewidth=2)
    ax.axvline(28,linestyle=":",color="gray",linewidth=1)
    ax.axvline(151,linestyle="--",color="gray",linewidth=1)
    ax.set_xlim(0,180)
    ax.set_ylim(0,1.9)
    ax.set_yticks([.50,1.32],["Verified 10s track","Manual candidate lineup"])
    ticks=[0,10,28,60,90,120,151,180]
    ax.set_xticks(ticks,[formatted_clock(t) for t in ticks])
    ax.set_xlabel("Game clock remaining — G06 Period 1")
    ax.set_title("FRI #22 Bertschy — human-reviewed tracking vs manual lineup estimates")
    ax.grid(axis="x",alpha=.12)
    fig.text(.10,.018,
        "Blue = reviewed video track; red ticks = two missing detection boxes. "
        "Green = candidate on-ice; grey = not listed (NOT proof of off-ice). "
        "Pale green = post-whistle provisional.",fontsize=8.5)
    fig.tight_layout(rect=(0,.075,1,1))
    fig.savefig(destination,dpi=185,bbox_inches="tight")
    plt.close(fig)

def run():
    data=preflight()
    observations,seconds,times=build(data)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bertschy_staging_",dir=OUTPUT.parent) as staging:
        out=Path(staging)
        write_csv(out/"bertschy_300_verified_clip_frame_records.csv",observations)
        write_csv(out/"bertschy_180_game_second_manual_context.csv",seconds)
        write_csv(out/"G06_P1_clock_evidence_ledger.csv",times)
        make_plot(seconds,observations,out/"bertschy_activity_timeline.png")
        manifest={
            "created_utc":datetime.now(timezone.utc).isoformat(),
            "verified_player":"FRI #22 Christoph Bertschy SIHF 150352",
            "human_review_scope":"S000:6 G06 P1 source video 3–13s; 300 frames",
            "target_box_count":298,"missing_box_indices":[122,182],
            "manual_lineup_game_seconds":180,
            "clock_evidence_rows":len(times),
            "pass_events_claimed_verified":0,
            "G07_image_files_accessed":False,
            "limits":[
              "Human physical identity continuity verified for 10-second clip only",
              "Historical frame audit predates later human verification",
              "No-box is not off-ice; manual non-listing is not verified off-ice",
              "Manual lineups are candidates, not automatically detected shifts",
              "Source film/game clock offset applies only in opening 151s live segment",
              "Later 12 lineup and 5 pass-note clock pairs require video confirmation",
              "No physical speed/distance, possession or passes inferred",
            ],
            "source_files":{
                label:{"path":rel(p),"sha256":sha(p)}
                for label,p in FILES.items()
            },
            "reviewed_video":{"path":rel(VIDEO),"sha256":sha(VIDEO)}
        }
        (out/"evidence_manifest.json").write_text(
            json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        description=(
            "# Bertschy G06 P1 activity evidence packet\n\n"
            "Contains a 300-frame human-reviewed track observation table, a separate "
            "180-second manual-candidate lineup timeline, and a provenance-aware "
            "clock ledger. Source 3–13s video equals game elapsed 0–10s. "
            "The 2 missing detections at local frames 122/182 are NOT substitutions. "
            "The opening 0–151s has observed film/clock anchors. Later narrated "
            "checkpoint pairs remain unverified, including known timestamp conflicts. "
            "No passing event has been verified in this packet. Rink calibration is "
            "not validated here. All original files and G07 remain untouched.\n")
        (out/"README.md").write_text(description,encoding="utf-8")
        checks={p.name:sha(p) for p in out.iterdir() if p.is_file()}
        (out/"SHA256SUMS.json").write_text(
            json.dumps(checks,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        check(not OUTPUT.exists(),"Output directory appeared during work")
        os.rename(out,OUTPUT)
    print("PASS — Evidence packet created",rel(OUTPUT))
    print("  300 clip records / 298 boxes / 2 no-box frames")
    print("  180 game seconds of candidate lineup context")
    print("  Sourced clock pairs:",len(times))
    print("  Timeline:",rel(OUTPUT/"bertschy_activity_timeline.png"))
    print("  No source overwrite. G07 untouched.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("preflight","run"))
    action=parser.parse_args().action
    if action=="preflight":
        preflight()
    else:
        run()
