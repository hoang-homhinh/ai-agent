# 03 – Dev (Minh) – PHẦN A: backend Python
Feature: `rd-office-dashboard` · Branch: `feature/rd-office-dashboard` · Ngày: 2026-11-29
Phạm vi lượt này: T-01..T-09, T-13, T-14, T-16, T-17 và phần route của T-18 (phục vụ `web/dist`). Chưa làm: T-10, T-11, T-12, T-15 (báo cáo cuối), T-18 (build + commit `dist`), T-19 (phần B, giao diện 3D). Không có task AI/OCR. Không commit.

## 1. Task
| Task | Trạng thái | File |
|---|---|---|
| T-01 hook.py | xong | `hook.py` (CR-05: `last_assistant_message` cắt 4000; thêm `message` cắt 600, `notification_type`) |
| T-02 jsonl_reader | xong | `rdoffice/jsonl_reader.py`, `tests/test_reader.py` (11 test) |
| T-03 status_md | xong | `rdoffice/status_md.py` |
| T-04 describe | xong | `rdoffice/describe.py` |
| T-05 state | xong | `rdoffice/state.py` (EventStore, build_state) |
| T-06 tokens | xong | `rdoffice/tokens.py` |
| T-07 inbox | xong | `rdoffice/inbox.py` |
| T-08 server | xong (phần backend) | `server.py`; `/` trả trang chữ "Chưa build giao diện" khi chưa có `web/dist` (mục 7.2); `/static` không tồn tại |
| T-09 watch_inbox | xong | `watch_inbox.py` |
| T-13 golden G01..G09 | xong | `tests/golden/G01..G10/`, `tests/test_golden.py`, `tests/golden_project.py`, `tests/golden/_make_golden.py` |
| T-14 skill + gitignore | xong | `~/.claude/skills/rd-office/SKILL.md` (NGOÀI repo, DevOps cần biết), `.gitignore`, `.gitattributes` (mới: `tests/golden/** -text`, giữ nguyên byte của fixture) |
| T-16 team | xong (backend) | `rdoffice/team.py`, `team.default.json`, route `PUT /api/team` trong `server.py`, `tests/test_team.py` |
| T-17 build_board + G10 | xong | `rdoffice/state.py: _build_board`, `tests/golden/G10_multi_feature/` |
| T-18 | một phần | chỉ phần route `web/dist`; chưa build/commit `dist` |

Test thêm ngoài danh sách spec: `tests/test_units.py` (status/describe/inbox/tokens), `tests/test_server.py` (tích hợp HTTP trên cổng ngẫu nhiên), `tests/test_watch.py` (watcher chạy bằng subprocess thật).

## 2. Lệnh test và KẾT QUẢ THẬT
```
cd D:\Vinh\ai-agent
C:/Python314/python.exe -m unittest discover -s tests
-> Ran 46 tests in ~9.5s   OK   (0 fail, 0 error)
```
Phân bổ: test_reader 11, test_golden 1 (chạy 10 case, 20 lần kiểm tra gồm các bước), test_team 8, test_units 15, test_server 6, test_watch 5.

Golden (đáp án `expected.json` VIẾT TAY theo bảng spec 12.3, không sinh từ code; so theo tập con):
| Case | Kết quả | Số bước kiểm |
|---|---|---|
| G01_full_pipeline | PASS | 1 (events_total 61, room 3 `[400s,200s]`, room 5 verdict PASS, gates done×3, lead waiting_pm) |
| G02_parallel_sessions | PASS | 3 (null→beta; alpha; beta) |
| G03_parallel_roles | PASS | 1 |
| G04_stale | PASS | 1 (duration 1901, current_tool Bash) |
| G05_log_robust | PASS | 3 (dòng dở, append `}`, xoay vòng) |
| G06_resume | PASS | 1 |
| G07_chat | PASS | 1 |
| G08_tokens | PASS | 1 (t1#1 = 184/100/opus, t1#2 = 6/200/sonnet) |
| G09_permission | PASS | 3 |
| G10_multi_feature | PASS | 3 |

Kiểm AC đo được bằng máy (không phải toàn bộ AC; AC giao diện thuộc phần B):
- AC-08: grep `anthropic|claude.ai|api.anthropic|urllib.request|http.client` trong `rdoffice/`, `server.py`, `watch_inbox.py` -> 0 kết quả. AC-06 phần Python: URL duy nhất là `127.0.0.1`/`localhost`. AC-25 phần Python: 0 ký tự CJK.
- AC-12: `Host: evil.com` 403; POST `Origin: http://evil.com` 403; `/api/doc?path=../../hook.py` 404; `/doc/f/diagrams/..%2F..%2Fhook.py` 404 (test_server).
- AC-21: thiếu/hỏng `team.json`, tên rỗng/25 ký tự/role lạ 400, Origin lạ 403, không còn `.tmp` (test_server + test_team).
- AC-07 (phần server): STATUS.md không đổi hash sau khi POST đủ kiểu; chỉ `inbox.jsonl`/`team.json` được ghi.
- AC-09 (phần watcher): tin mới in ≤ 3 s, khởi động lại không phát lại, heartbeat ghi mỗi 5 s, `--ack` không ghi file.
- AC-18: pipe-test hook.py: stdin rỗng và JSON hỏng đều exit 0; Stop dài 5000 ký tự ghi 4000 + "…"; Notification ghi `notification_type` và `message` (600 + "…").
- AC-05 (log tổng hợp ≈ 40 MB, 73k sự kiện, `.old` + file chính): lần đầu 1.7 s (≤ 3 s); không đổi 0.1 s (≤ 0.3 s); thêm 100 dòng 0.45 s (≤ 0.5 s, sát ngưỡng); đỉnh bộ nhớ tiến trình khi test 241 MB (≤ 400 MB).
- AC-14 (trên events.jsonl thật): Linh có lượt `a8df…#1`, `#2` (nối tiếp) và thêm `#3` (xem mục 4, điểm 9); Khánh có lượt của rd-2-architect; agent `agent_type:""` không xuất hiện.

## 3. Chạy thử server trên events.jsonl thật
`python server.py --no-open --port 4799` (đã tắt sau khi chạy, không còn process treo).
- `/api/health` -> `{"app":"rd-office","v":1,"pid":…}`; `Host: evil.com` -> 403; `/` -> trang chữ "Chưa build giao diện…".
- `/api/state` lần đầu 0.25 s, lần sau 0.016 s. Log thật 754 sự kiện, 1 dòng hỏng (dòng 693 là `}` lẻ do ghi chen của hook async, đúng kịch bản G05; server bỏ qua và báo `bad_lines`).
- Roots: repo + một thư mục `rd-demo` trong scratchpad (tự phát hiện từ đường dẫn tuyệt đối trong log theo mục 6.3). Feature đã biết: `rd-office-dashboard`, `agent-l`.
- Chế độ "tất cả": `selected.mode = "all"`, board có 2 hồ sơ: `rd-office-dashboard ▲ running need_role 3 desk-3` và `agent-l ● gate -> pm`; attention `["gate"]`; lead `waiting_pm`.
- Chế độ `?feature=rd-office-dashboard`: 8 phòng; BA done (3 lượt), Architect done (10 lượt), Dev running (lượt `af43…#1`, 805 s, 56 tool, token 354.591 mới / 7.77 tr đọc cache, `claude-sonnet-5-5`), vai 4 `skipped` (theo STATUS), vai 5–8 idle; không có agent `agent_type:""`.
- Token đọc được từ transcript thật cho mọi lượt có transcript (ví dụ Architect lượt 1: 205.945 mới / 1.96 tr cache, `claude-opus-5-5`).
- Lệnh thử còn lại: dừng server bằng `Stop-Process` theo PID (đã làm).

## 4. Điểm lệch / chỗ spec chưa nói rõ (đã chọn, nêu lý do)
1. **`feature` vắng trong `/api/state`**: `selected.mode = "all"`, các khối 1-feature (`status/rooms/gates/gate_box/folder`) là `null` (mục 7.5), còn `selected.feature` vẫn điền feature mặc định theo `last_activity` (mục 6.3, G02 yêu cầu "feature=null -> selected beta"). Hai mục spec nhất quán theo cách này. Thêm trường `selected.mode`.
2. **`role` trong inbox**: mục 7.4 nói "role là số", mục 6.6 và 7.5 nói `rd-N-…`. Chọn **chuỗi `rd-N-…`** khi lưu/trả về (client lọc `role == "rd-N-…"`); `validate_message` vẫn nhận số 1..8 và chuẩn hóa. Phần B nên gửi chuỗi.
3. `board.features[].need_role` = số vai, hoặc chuỗi `"gate"` khi chờ chốt, hoặc `null`. Thêm trường `complete` (STATUS hoàn tất và không còn lượt) để giao diện ẩn hồ sơ ở chế độ lọc 1 feature; chế độ "tất cả" chỉ liệt kê feature đang hoạt động đúng mục 6.7.
4. **Khi lọc 1 feature**, `board.features` luôn chứa feature đó (kể cả đã hoàn tất, kèm `complete: true`).
5. `people[].status = "done"` chỉ khi lượt xong gần nhất trong 24 giờ và là lượt mới nhất của vai (spec nói "đang rảnh" nhưng không nêu hạn), tránh dấu XONG vĩnh viễn trên dữ liệu cũ.
6. `PostToolUse` của agent đến muộn ≤ 3 s sau `SubagentStop` thì bỏ qua thay vì tạo lượt suy luận mới (hook async có thể đảo thứ tự).
7. `Notification` không phải `permission_prompt` bị bỏ qua khi tính trạng thái Team Lead (nếu không, `waiting_pm` sẽ biến thành `working` khi có thông báo rảnh). Với `PermissionRequest`/`Notification` không có agent_id, ngoài `tool_name` còn lấy tên tool từ `message` ("permission to use X") để gán đúng lượt đang chờ.
8. Tên đội (`team`) và cảnh báo `team_invalid` đọc lại mỗi request, nằm ngoài cache 1 s (để đổi tên có hiệu lực ngay, đúng AC-21).
9. **Quan sát về dữ liệu thật, cần Team Lead/PM biết**: Claude Code không phát `SubagentStart` mỗi lần `SendMessage` nối tiếp (chỉ có `SubagentStop`). Theo luật mục 6.1 ("Stop không có run mở -> run độ dài 0, `start_inferred`") các lượt này hiện thành lượt **0 giây** (ví dụ Linh `#3`, Khánh `#2/#4/#6/#8`). Token vẫn đúng vì tính theo cửa sổ thời gian của lượt cùng file transcript. Gợi ý (chưa làm vì lệch spec): với Stop không có run mở, lấy `start` = `ts` của `SendMessage` main gần nhất trước đó. Cần Architect/PM quyết.
10. Golden: fixture dùng chuỗi `{CASE}` thay bằng thư mục tạm; thêm bước `append_file`/`rotate_file` (đọc từ file trong case, tránh phải escape JSON lồng); `project()` bổ sung `room_keys`, `verdicts`, `current_tools`, `gate_box`, `log_kinds` để kiểm đúng các ý "room X không có", verdict, current_tool, log chứa 1 `handback`. Ở G02, với `alpha` các phòng 1, 2 cũng hiện `done` (nguồn STATUS) nên `room_keys` kỳ vọng là `["1","2","3","4"]`; ý "room 6 không có" vẫn được kiểm.
11. Thứ tự `warnings`: `parallel_roles`, `role_double_booked`, `too_many_features`, `stale`, rồi cảnh báo hệ thống (`status_missing`, `feature_name_conflict`, `bad_lines`, `no_log`, `team_invalid`). G10 bước 2 có `role_double_booked` rồi `too_many_features`.
12. `watch_inbox.py` in lệnh ack dạng `"<python.exe>" "<đường dẫn script>" --ack <id>` (dùng `sys.executable`), không phải `python D:/…` như ví dụ; ≈ 90 ký tự nên vẫn nằm trong 200 ký tự hook cắt.
13. Tác dụng phụ của pipe-test T-01: `hook.py` ghi thêm vào `events.jsonl` thật: 2 dòng `session_id:"t-hooktest"` (Stop, Notification) và 1 dòng `{}`+ts do stdin rỗng. Không phải rd, giao diện bỏ qua; tôi không sửa/xóa file.

## 5. Lưu ý cho phần B / DevOps / Team Lead
- Việc thêm hook `Notification` và `PermissionRequest` vào `~/.claude/settings.json` là của Team Lead (CR-04); `hook.py` đã sẵn sàng.
- File ngoài repo: `~/.claude/skills/rd-office/SKILL.md`.
- `GET /api/state` trả đủ khối `board`, `team`, `chat.messages` (có `role`), `attention`, `warnings` như mục 7.1/7.5; phần B đọc theo `selected.mode`.
- Chạy 1 lệnh: `python server.py` (mặc định cổng 4777); khi chưa có `web/dist` thì `/` trả hướng dẫn build, API vẫn chạy.
