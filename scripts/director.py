#!/usr/bin/env python3
"""Offline action/game storyboard work-order planner. Python 3.10+ stdlib only."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

SCHEMA = "wishfilm/v1"
ACTION_NEGATIVES = ["肢体穿模", "关节反折", "动作发软", "武器消失", "武器瞬移", "多余肢体", "角色换脸", "服装漂移", "无故慢动作", "冻结帧凑时长"]
GAME_NEGATIVES = ACTION_NEGATIVES + ["现代电影镜头语言混入游戏视角", "HUD文字乱码", "准星漂移", "第一人称身体比例异常"]
TEMPLATES = [
    ("建立围困", "全景", 4.0, "后脚蹬地、重心下压、持刀手护于肋侧，目光锁定包围缺口", "敌人先合围，主角后撤半步并读出攻击前摇", "低位蓄势 → 重心转移 → 双脚重新站稳"),
    ("闪避反制", "中近景", 5.0, "前脚外侧落点、髋部先转、肩线跟随，武器从防守轨迹进入反击轨迹", "首个敌人攻击落空，主角侧闪并以一次完整物理链反制", "接近 → 接触 → 施力 → 敌人响应 → 武器与身体回稳"),
    ("突破收尾", "中景转近景", 4.0, "支撑脚朝向目标、核心收紧、武器止于明确终点，另一手保持平衡", "主角主动突破包围缺口，敌人让出通路，主角保持戒备退出", "蓄势 → 主动发力 → 命中或逼退 → 惯性吸收 → 稳定收尾"),
]


def load_rules(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def make_plan(wish, mode, shots, rules, camera_mode, hud, aspect):
    pid = "WF-" + hashlib.sha256((mode + wish).encode("utf-8")).hexdigest()[:10]
    is_game = mode == "game"
    assets = [
        {"asset_id": "CHAR_HERO", "kind": "character", "lock": "identity+outfit+body+weapon_hand", "anchor": "assets/CHAR_HERO/three-view.png"},
        {"asset_id": "ENV_MAIN", "kind": "environment", "lock": "layout+lighting+axis+weather", "anchor": "assets/ENV_MAIN/master.png"},
        {"asset_id": "PROP_WEAPON", "kind": "prop", "lock": "geometry+scale+grip+state", "anchor": "assets/PROP_WEAPON/multi-view.png"},
    ]
    if is_game:
        assets.append({"asset_id": "HUD_MAIN", "kind": "post_overlay", "lock": "game_ui_layout+safe_area", "anchor": "assets/HUD_MAIN/overlay.png" if hud else None})
    plan = {
        "schema_version": SCHEMA,
        "project_id": pid,
        "title": wish[:36],
        "wish": wish,
        "mode": mode,
        "status": "plan_only",
        "aspect_ratio": aspect,
        "revision": 1,
        "asset_registry": assets,
        "director_rules": rules["game" if is_game else "action"],
        "continuity": {"screen_direction": "left_to_right", "entry_state": "主角被包围且保持完整武器", "exit_state": "主角突破包围，武器与服装状态不变", "tail_frame_handoff": True},
        "shots": [],
        "execution": {"anchor_engine": "sd2.6", "video_engine": "freevideo", "dispatch": "request_files_only_until_real_tool_schema_or_endpoint_is_configured", "max_parallel": 1, "failure_policy": "unknown_then_recover_no_blind_retry", "repair_scope": "single_shot"},
    }
    for i in range(shots):
        purpose, size, duration, pose, action, physics = TEMPLATES[i % len(TEMPLATES)]
        shot_id = f"S{i+1:03d}"
        game_camera = {"mode": camera_mode, "move": ["跟随并保持角色位于画面安全区", "视角随角色闪避转向但不脱离目标", "视角朝出口推进并保持游戏操作可读性"][i % 3]}
        camera = game_camera if is_game else {"mode": "cinematic_action", "shot_size": size, "move": ["低机位横移跟随", "贴身影随动作后快速稳住", "随突破方向推进后停在结果姿态"][i % 3]}
        plan["shots"].append({
            "shot_id": shot_id,
            "revision": 1,
            "status": "planned",
            "duration_sec": duration,
            "motion_class": "high_speed_action",
            "purpose": purpose,
            "asset_refs": [a["asset_id"] for a in assets if a["kind"] != "post_overlay"],
            "camera": camera,
            "action_beats": [
                {"time": "0.0-25%", "beat": "明确起势与空间关系", "pose_anchor": pose},
                {"time": "25-75%", "beat": action, "pose_anchor": pose},
                {"time": "75-100%", "beat": physics + "；保留可剪辑余量", "pose_anchor": "动作终点解剖稳定、支撑脚落地、武器仍在原手且轮廓完整"},
            ],
            "physical_chain": physics,
            "continuity_in": plan["continuity"]["entry_state"] if i == 0 else f"S{i:03d}.accepted_tail_frame",
            "continuity_out": "动作方向、角色位置、武器握持与下一镜一致",
            "negative_constraints": GAME_NEGATIVES if is_game else ACTION_NEGATIVES,
            "requests": [
                {"request_id": shot_id + "-KF", "engine": "sd2.6", "kind": "pose_anchor_keyframe", "asset_refs": [a["asset_id"] for a in assets if a["kind"] != "post_overlay"], "output": f"requests/{shot_id}-keyframe.json"},
                {"request_id": shot_id + "-VID", "engine": "freevideo", "kind": "image_to_video", "depends_on": shot_id + "-KF", "duration_sec": duration, "output": f"requests/{shot_id}-video.json"},
            ],
            "qc": {"required": ["pose_anchor_present", "weapon_persistence", "limb_contact", "action_direction", "identity_lock", "tail_frame_match"], "status": "not_run"},
        })
    if is_game:
        plan["post_production"] = {"hud_allowed": hud, "hud_asset_id": "HUD_MAIN" if hud else None, "rule": "HUD/UI后期叠加，不让视频模型生成关键文字"}
    return plan


def validate(plan):
    errors = []
    if plan.get("schema_version") != SCHEMA:
        errors.append("schema_version不匹配")
    assets = {a.get("asset_id") for a in plan.get("asset_registry", [])}
    shots = plan.get("shots", [])
    if not shots:
        errors.append("shots为空")
    for shot in shots:
        sid = shot.get("shot_id", "?")
        duration = shot.get("duration_sec", 0)
        if shot.get("motion_class") == "high_speed_action" and not 3 <= duration <= 6:
            errors.append(f"{sid}: 高速动作必须为3–6秒")
        if not shot.get("action_beats") or any(not b.get("pose_anchor") for b in shot["action_beats"]):
            errors.append(f"{sid}: 每个动作节拍缺少姿态锚点")
        if not shot.get("negative_constraints"):
            errors.append(f"{sid}: 缺少负面约束")
        missing = set(shot.get("asset_refs", [])) - assets
        if missing:
            errors.append(f"{sid}: 未登记资产 {sorted(missing)}")
    if plan.get("mode") == "game":
        rules = plan.get("director_rules", {})
        if rules.get("camera_mode") not in ["over_shoulder", "first_person", "free"]:
            errors.append("游戏镜头模式无效")
        camera_and_action = [{"purpose": s.get("purpose"), "camera": s.get("camera"), "action_beats": s.get("action_beats")} for s in shots]
        text = json.dumps(camera_and_action, ensure_ascii=False)
        for term in rules.get("forbidden_film_terms", []):
            if term in text:
                errors.append(f"游戏视角混入禁用电影语言: {term}")
    return errors


def emit_requests(plan, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for shot in plan["shots"]:
        for request in shot["requests"]:
            payload = dict(request)
            payload.update({"project_id": plan["project_id"], "wish": plan["wish"], "shot_id": shot["shot_id"], "prompt": {"purpose": shot["purpose"], "camera": shot["camera"], "action_beats": shot["action_beats"], "negative_constraints": shot["negative_constraints"]}, "status": "awaiting_real_engine_adapter"})
            (out / Path(request["output"]).name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    plan_p = sub.add_parser("plan")
    plan_p.add_argument("--wish", required=True)
    plan_p.add_argument("--mode", choices=["action", "game"], default="action")
    plan_p.add_argument("--shots", type=int, default=3)
    plan_p.add_argument("--camera-mode", choices=["over_shoulder", "first_person", "free"], default="over_shoulder")
    plan_p.add_argument("--hud", action="store_true")
    plan_p.add_argument("--aspect", default="16:9")
    plan_p.add_argument("--rules", default=str(root / "references" / "director-rules.json"))
    plan_p.add_argument("--out", required=True)
    plan_p.add_argument("--requests-dir")
    val_p = sub.add_parser("validate")
    val_p.add_argument("plan")
    emit_p = sub.add_parser("emit-requests", help="从已丰富或返修的工单重新生成执行器请求文件")
    emit_p.add_argument("plan")
    emit_p.add_argument("--requests-dir", required=True)
    rep_p = sub.add_parser("repair")
    rep_p.add_argument("plan")
    rep_p.add_argument("--shot", required=True)
    rep_p.add_argument("--note", required=True)
    rep_p.add_argument("--out", required=True)
    args = p.parse_args()
    if args.command == "plan":
        if not 1 <= args.shots <= 12:
            p.error("--shots必须为1–12")
        rules = load_rules(args.rules)
        rules["game"]["camera_mode"] = args.camera_mode
        rules["game"]["hud_allowed"] = args.hud
        plan = make_plan(args.wish, args.mode, args.shots, rules, args.camera_mode, args.hud, args.aspect)
        errors = validate(plan)
        if errors:
            raise SystemExit("\n".join(errors))
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.requests_dir:
            emit_requests(plan, args.requests_dir)
        print(json.dumps({"ok": True, "plan": args.out, "shots": len(plan["shots"]), "status": plan["status"]}, ensure_ascii=False))
    elif args.command == "validate":
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        errors = validate(plan)
        print(json.dumps({"ok": not errors, "errors": errors, "shots": len(plan.get("shots", []))}, ensure_ascii=False))
        raise SystemExit(1 if errors else 0)
    elif args.command == "emit-requests":
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        errors = validate(plan)
        if errors:
            raise SystemExit("\n".join(errors))
        emit_requests(plan, args.requests_dir)
        count = sum(len(shot["requests"]) for shot in plan["shots"])
        print(json.dumps({"ok": True, "requests_dir": args.requests_dir, "requests": count}, ensure_ascii=False))
    else:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        revised = copy.deepcopy(plan)
        target = next((s for s in revised["shots"] if s["shot_id"] == args.shot), None)
        if target is None:
            raise SystemExit(f"找不到镜头 {args.shot}")
        revised["revision"] += 1
        target["revision"] += 1
        target["status"] = "needs_regeneration"
        target["repair_note"] = args.note
        target["qc"]["status"] = "not_run"
        downstream = []
        for shot in revised["shots"]:
            if shot["shot_id"] > args.shot:
                shot["status"] = "stale_due_to_upstream_revision"
                downstream.append(shot["shot_id"])
        revised["repair_queue"] = [{"shot_id": args.shot, "note": args.note, "invalidated_downstream": downstream}]
        revised["status"] = "repair_planned"
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(revised, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "repaired_shot": args.shot, "invalidated_downstream": downstream}, ensure_ascii=False))

if __name__ == "__main__":
    main()
