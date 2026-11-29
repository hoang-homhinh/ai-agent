"""project(state) -> dạng so sánh của golden test (mục 12.2)."""


def project(state):
    st = state.get("status")
    rooms, room_keys, verdicts, tokens, cur_tools = {}, [], {}, {}, {}
    for r in state.get("rooms") or []:
        if r["status"] == "idle":
            continue
        k = str(r["role"])
        room_keys.append(k)
        rooms[k] = {"status": r["status"],
                    "runs": [{"round": v["round"], "status": v["status"], "duration_s": int(round(v["duration_s"])),
                              "desc": v["desc"]} for v in r["runs"]]}
        if r.get("verdict"):
            verdicts[k] = r["verdict"]
        for v in r["runs"]:
            if v["tokens"] is not None:
                tokens[v["run_id"]] = {"new": v["tokens"]["new"], "cache_read": v["tokens"]["cache_read"],
                                       "model": v["tokens"]["model"]}
            if v["current_tool"]:
                cur_tools[k] = v["current_tool"]["name"]
    gb = state.get("gate_box")
    kinds = {}
    for e in state.get("log") or []:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    b = state.get("board") or {}
    return {
        "selected_feature": state["selected"]["feature"],
        "events_total": state["server"]["events_total"],
        "bad_lines": state["server"]["bad_lines"],
        "rooms": rooms, "room_keys": room_keys, "verdicts": verdicts, "current_tools": cur_tools,
        "active_gate": st["active_gate"] if st else None,
        "gates": [g["state"] for g in (state.get("gates") or [])],
        "gate_box": ({"files": [f["name"] for f in gb["files"]], "pending_approve_id": gb["pending_approve_id"]}
                     if gb else None),
        "folder_at": state["folder"]["at"] if state.get("folder") else None,
        "warnings": [{"code": w["code"], "roles": w.get("roles", [])} for w in state["warnings"]],
        "lead_state": state["lead"]["state"], "attention": state["attention"],
        "messages": [{"id": m["id"], "status": m["status"],
                      "reply_text": m["reply"]["text"] if m["reply"] else None} for m in state["chat"]["messages"]],
        "watcher_alive": state["chat"]["watcher_alive"],
        "tokens": tokens, "log_kinds": kinds,
        "board": {
            "features": {f["feature"]: {"state": f["state"], "need_role": f["need_role"],
                                        "folder_at": f["folder"]["at"], "waiting": f["folder"]["waiting"]}
                         for f in b.get("features", [])},
            "people": {str(p["role"]): {"status": p["status"],
                                        "doing": p["doing"]["feature"] if p["doing"] else None,
                                        "queue": [q["feature"] for q in p["queue"]]}
                       for p in b.get("people", [])},
            "warnings": [{"code": w["code"], "roles": w.get("roles", [])} for w in b.get("warnings", [])],
        },
    }
