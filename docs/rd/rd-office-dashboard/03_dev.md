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

---

# PHẦN B: giao diện 3D (T-10, T-11, T-12, T-18, T-19, hoàn thiện T-15)
Ngày: 2026-11-29. Không commit.

## B1. Task
| Task | Trạng thái | Ghi chú |
|---|---|---|
| T-10 khung `web/` | xong | Chép cấu hình Vite/TS/lockfile từ `mock3d/`, `npm ci`, không Google Fonts, `index.html` tiêu đề "Phòng R&D". `src/api/{types,poll}.ts`: poll 2 s (tab ẩn 10 s, lỗi 5 s), POST inbox, PUT team, GET doc |
| T-11 cảnh | xong | `scene/*` chép từ `mock3d/src` (spec 9.0). `data/rdWorld.ts` (RdWorld.apply(state) + tick đi 2.2 m/s), `rd/RdLayer.tsx` (thật, đọc `board`), `anim/director.ts` + `anim/route.ts`, `rd/team.ts` |
| T-12 lớp HTML | xong | `ui/Header.tsx` (header, 6 thẻ số liệu, dải/biểu ngữ chốt, lọc feature mặc định "Tất cả"), `ui/PersonCard.tsx` (2 tab Trạng thái/Chat, Làm lại/Dừng, ✎ đổi tên), `ui/Panels.tsx` (nhật ký, panel phải), `ui/ChatThread.tsx` (chat Claude và chat theo người, 3 trạng thái, "Xem thêm"), `ui/Timeline.tsx` (8 làn, nhãn 12 px), `ui/GateModal.tsx` (nhiều chốt, viewer, xác nhận lần 2, khóa khi pending), `ui/NewRequest.tsx`, `ui/markdown.ts`; tiêu đề tab "(!)" và favicon chấm đỏ trong `App.tsx` |
| T-18 | xong | `npm run build` -> `web/dist` (index.html + 1 JS 1.4 MB + 1 CSS + favicon), COMMIT theo đồng ý của PM. Build lại 2 lần cho đúng cùng hash (AC-28). Server phục vụ dist; không có Node vẫn chạy |
| T-19 | xong | `?mock=overview|walk|gate|perm`, `&theme=night`, `&view=chat|team|meeting`, `&tab=log|chat`, `&sel=<vai>`; `web/scripts/shoot.mjs` (ảnh + fps + chặn request ngoài) |
| T-15 | xong | file này |

Backend làm thêm theo yêu cầu Team Lead: **sửa điểm 5 (lượt 0 giây)**. `hook.py` giữ thêm `tool_input.to` (INPUT_KEEP). `state.py`: lượt không có SubagentStart (Stop hoặc hoạt động của agent_id đã từng xong) lấy `start` = ts của PreToolUse `SendMessage` main gần nhất có `to` = agent_id đó, sau lượt trước; không có `to` thì giữ luật cũ. Thêm 2 test `ResumeStartTest` (có `to` -> `[50, 60]`; không có -> `[50, 0]`). Golden G01..G10 vẫn xanh. Lưu ý: log cũ không có `to` nên các lượt 0 giây cũ vẫn còn; sự kiện mới sẽ đúng.

## B2. Kết quả test và kiểm tra (thật)
- `python -m unittest discover -s tests`: **Ran 48 tests OK** (46 cũ + 2 mới), golden G01..G10 PASS.
- `cd web && npx vitest run`: **2 file, 12 test pass** (`anim.test.ts`: director 6 ca theo bảng 9.4 + route 2 ca trên mọi cặp chỗ, không xuyên bàn Claude; `markdown.test.ts`: `<script>` thành chữ, bảng/list/code, ảnh chỉ `diagrams/*.png`, link không có href).
- `npm run build`: sạch lỗi TS (`tsc -b` + vite).
- AC-06 (web/src + index.html): không có URL ngoài, không `fonts.googleapis`; shoot.mjs ghi nhận 0 request tới host ngoài khi tải trang. AC-08 web/src: 0 kết quả. AC-25: 0 ký tự CJK trong `web/src`, `web/index.html`, `server.py`; `document.body.innerText` ở `?mock=overview|walk|perm` và dữ liệu thật: 0 ký tự CJK. Riêng `?mock=gate` có chữ Nhật vì **khung duyệt hiển thị nguyên văn `02_spec.md` thật** (tài liệu có nhắc "済"); đó là nội dung tài liệu, không phải chữ của giao diện. AC-22(c): không có xưng hô giới tính (grep chỉ khớp thẻ HTML `<em>`).
- Tương tác (playwright, chạy trên server thật): Duyệt cần 2 lần bấm (ô xác nhận hiện), khi chốt không còn thì lỗi server hiện ngay dưới ô nhập; "Gửi góp ý" rỗng bị chặn; "Yêu cầu mới" chặn tiêu đề/mô tả rỗng và tên feature sai mẫu; "Làm lại" thiếu lý do bị chặn; tiêu đề tab "(!) Phòng R&D" khi có chốt (AC-19); `prefers-reduced-motion`: `window.__rd.anim.active === 0` sau 2,6 s, trong khi bình thường là 3 (AC-27).
- Dữ liệu thật: `python server.py --no-open --port 4799`, tải `/` từ `web/dist`, cảnh hiển thị đúng bàn Dev đang chạy (Minh), XONG ở bàn đã xong, chip chờ duyệt ở phòng PM, nhật ký/dòng thời gian/token thật. Đã tắt server (không còn process).

## B3. fps (Chrome GPU thật, ANGLE D3D11, 1600x1000, `scripts/shoot.mjs`)
| Cảnh | fps | draw call |
|---|---|---|
| Toàn cảnh/Tòa nhà ngày (mock) | 44 | 592 |
| Tòa nhà dữ liệu thật | 52 | 582 |
| Đêm (mock) | 44 | 605 |
| Phòng PM + khung duyệt | 49-51 | 317 |
| Phòng chung | 55-60 | 372-390 |
| Camera bay liên tục qua 5 khu | 36 | 382 |
Đạt ngưỡng CR-14 (>= 35; camera bay >= 30; draw call <= 700).

## B4. Ảnh chụp (đã tự xem)
`docs/rd/rd-office-dashboard/shots/`: `real_overview.png` (dữ liệu thật), `real_team.png`, `mock_overview.png` (ngày), `mock_night.png` (đêm), `mock_walk.png` (người đang đi cầm hồ sơ), `mock_gate.png` (khung duyệt + viewer), `mock_perm_team.png` (chờ cấp quyền, góc gần), `mock_chat.png` (chat theo người), `mock_log.png`.

## B5. Hai lỗi Team Lead nêu, đã sửa trong bản thật
- (a) Chồng nhãn: ở góc xa chỉ còn ô số trên bàn (+ FAIL) và dấu XONG; chip tên/bong bóng tool chỉ hiện ở góc gần (Phòng chung, Phòng PM) và tên đầy đủ chỉ khi rê chuột/chọn; biển "Chờ cấp quyền" dời sang cạnh bàn.
- (b) Panel phải cuộn được (`.pc { overflow-y: auto }`), thẻ người dài không bị cắt dòng cuối.

## B6. Điểm lệch spec / quyết định trong phần B
1. `route()` không có sẵn trong `mock3d/src` như spec nói; viết mới ở `anim/route.ts` (đồ thị làn trên mặt bằng team-office thật: làn sau z=0.55, làn giữa z=5.8, hành lang x=0.6/17.2/19.75, vòng qua bàn Claude, cửa phòng PM, khu thư giãn), có test không xuyên bàn. Mặt bằng 9.2 trong spec (bàn z=2.0, x 2.4..) là của bản 2 khu cũ; theo 9.0 (ưu tiên) dùng chỗ ngồi của `mock3d` (`RD_SEATS`).
2. Hoạt ảnh: finisher (vai xong) cầm hồ sơ rời bàn mình tới `desk-N`/`pm`/`lead` rồi về chỗ rảnh; Claude mang hồ sơ từ `lead` tới bàn vai mới chạy rồi về ghế. Hồ sơ đang bị cầm không vẽ ở chỗ tĩnh. Mỗi vai có 1 chỗ rảnh cố định (sofa, ghế lười, bóng bàn). Poll chậm/tab ẩn: nhân vật đi tiếp tới đích tính lại từ state mới nhất; `prefers-reduced-motion` hoặc lần poll đầu: đặt thẳng vào chỗ.
3. Bầu trời theo giờ thật; nút giao diện sáng/tối ép ngày/đêm, "theo hệ thống" dùng giờ thật.
4. "Chat với Claude" (tab) và chat theo người đều dùng cùng luồng inbox; tab người gửi `role` dạng chuỗi `rd-N-…` (quyết định của Team Lead).
5. Chưa làm (ngoài phạm vi ghi trong spec là tùy chọn): `--replay-speed`, vitest cho từng component UI (chỉ có test director/route/markdown), test tự động ảnh chụp.
6. `web/dist` chứa 1 JS 1.4 MB (Vite cảnh báo chunk > 500 kB; chấp nhận theo spec mục 14: không tách chunk để dist ổn định).
