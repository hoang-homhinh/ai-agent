# SPEC – rd-office-dashboard
Phiên bản: v2 (giao diện 3D) · Ngày: 2026-11-29 · Vai: Solution Architect
Nguồn: `01_requirement.md` bản 2 (PM duyệt 2026-11-29) + Change request CR-01..CR-14 của PM (2026-11-29, mục 13; CR-11 đã bị CR-12 thay thế; CR-14 thay bố cục 3D của CR-12 bằng cảnh team-office)

> Công cụ nội bộ, không phải nghiệp vụ kiểm toán. Không có task AI/OCR nên **bước 4 (rd-4-ai-ocr) bỏ qua**.
> Mọi logic hiển thị là luật Python xác định. Không gọi model ở bất kỳ đâu (BR-17).

## 1. Mục tiêu & phạm vi
- Một server local (`python server.py`, Python stdlib) đọc file theo chu kỳ (polling) và phục vụ một trang web dựng sẵn (`web/dist`, React + three.js): **văn phòng 3D** gồm phòng làm việc chung (8 bàn có bảng tên theo quy trình, bàn Claude · Team Lead ở giữa, góc sofa) và phòng PM (CR-09, CR-12). Nhân vật đi lại theo sự kiện thật: rảnh thì ngồi sofa, được giao việc thì về bàn và đèn bàn bật, xong thì có dấu "XONG" và cầm hồ sơ chuyền đi. Cảnh hiển thị nhiều feature song song (CR-13). Kèm nhật ký, dòng thời gian, token/model, chat (chung và theo từng người), khung duyệt có viewer tài liệu. Toàn bộ chữ tiếng Việt (CR-10).
- Nguyên tắc UX (theo CR): PM không điều khiển từng agent. PM chỉ có 4 việc **Giao việc · Duyệt · Xem · Can thiệp**, cộng chat tự do. Mọi thao tác của PM là **một dòng ghi vào `inbox.jsonl`**. Team Lead đọc dòng đó và tự thực hiện.
- Ngoài phạm vi: deploy/cloud/đăng nhập, dashboard tự gọi/dừng agent, quy đổi USD, chat khi terminal đã đóng, cấp quyền tool từ dashboard (CR-04: vẫn phải làm trong terminal).

## 2. Input / Output
| Loại | File | Ai ghi | Dashboard |
|---|---|---|---|
| Sự kiện hook | `events.jsonl` + `events.jsonl.old` (cạnh `hook.py`) | hook.py | đọc tăng dần |
| Tiến độ | `<root>/docs/rd/<feature>/STATUS.md` | Team Lead | đọc (cache mtime) |
| Tài liệu vai | `<root>/docs/rd/<feature>/0N_*.md`, `diagrams/*.png` | các vai | đọc (viewer) |
| Transcript con | `~/.claude/projects/…/<session>/subagents/agent-<id>.jsonl` | Claude Code | đọc tăng dần (token) |
| Hộp thư | `inbox.jsonl` (cạnh server.py, gitignore) | **server.py** (file duy nhất) | ghi + đọc |
| Con trỏ watcher | `.inbox_cursor.json` (gitignore) | watch_inbox.py | đọc (heartbeat) |

Dữ liệu thật đã kiểm chứng (events.jsonl, 2026-11-29). Các điểm này **ảnh hưởng thiết kế**:
- Cùng `agent_id` có thể có **2 lần SubagentStart** (agent `a8df…` được nối tiếp bằng `SendMessage`). Vì vậy lượt chạy phải định danh bằng `agent_id#k`, không chỉ bằng `agent_id`. Prototype bị lỗi ở điểm này.
- Có SubagentStop của agent **không phải rd** (`agent_type: ""`, ví dụ agent gợi ý prompt). Các sự kiện này phải bỏ qua.
- `UserPromptSubmit` của phiên chính có thể là **bàn giao của subagent** (`prompt` bắt đầu `<agent-message from="<id>">` và chứa `[Subagent hand-back]`), không phải tin PM.
- Thứ tự dòng trong file có thể lệch `ts` vì hook chạy async. Phải sắp xếp theo `ts` khi dựng trạng thái.
- Phần lớn đường dẫn feature nằm trong `tool_input.command` của Bash, không chỉ trong `file_path`.
- Transcript con có `timestamp` ISO-8601 (UTC, có `Z`). Một `message.id` lặp 2–3 dòng. Lượt nối tiếp ghi **cùng một file transcript**.
- Đường dẫn transcript con suy ra được từ `transcript_path` của sự kiện: `<transcript_path bỏ .jsonl>/subagents/agent-<agent_id>.jsonl`.
- Máy có Chrome (GPU, WebGL2), Node 24 và repo tham khảo `D:\Vinh\team-office` (Vite 8, React 19, three 0.187, @react-three/fiber/drei) đã có `node_modules`. Node **chỉ** cần khi build giao diện; lúc chạy chỉ cần Python (CR-09).

## 3. Kiến trúc & luồng xử lý
![architecture](diagrams/architecture.png)
![states](diagrams/states.png)

### 3.1 Cấu trúc file (tất cả mới, trừ hook.py)
```
D:\Vinh\ai-agent\
  hook.py                  (SỬA nhỏ theo CR-05/CR-04 – T-01)
  server.py                CLI + HTTP (ThreadingHTTPServer); không chứa logic nghiệp vụ
  watch_inbox.py           watcher cho Monitor của Team Lead (+ --ack, --once)
  rdoffice/__init__.py
  rdoffice/jsonl_reader.py IncrementalJsonlReader – đọc tăng dần, chịu xoay vòng/dòng dở (BR-16)
  rdoffice/status_md.py    parse_status(), discover_features()
  rdoffice/describe.py     describe(tool, tool_input) -> câu tiếng Việt; classify_prompt()
  rdoffice/tokens.py       TokenReader – token theo lượt (BR-13)
  rdoffice/team.py         load_team(), save_team(), validate_name() (CR-08)
  rdoffice/inbox.py        validate_message(), append_message(), read_messages(), message_status()
  rdoffice/state.py        EventStore + build_state(feature, session, now) -> dict (mục 7.1)
  web/                     (CR-09) dự án Vite riêng – chép package.json/package-lock.json/tsconfig*/vite.config.ts từ team-office
    index.html             tiêu đề "Phòng R&D", KHÔNG link font ngoài
    src/main.tsx, App.tsx, styles.css
    src/api/types.ts       kiểu TS của /api/state (mục 7.1, 7.5)
    src/api/poll.ts        poll 2 s (ẩn tab 10 s, lỗi 5 s), giữ prev/next, POST inbox, PUT team
    src/scene/layout.ts    mặt bằng + route() (chép từ mock3d)
    src/scene/{Scene,Building,Furniture,Person,Folder,DeskState,Labels,Lighting,CameraRig}.tsx
    src/scene/{Merge.tsx,Block.tsx,materials.ts,textures.ts}   chép nguyên từ team-office
    src/anim/director.ts   diff prev→next board → hàng đợi hoạt ảnh từng nhân vật (mục 9.4)
    src/ui/{Header,Strip,PersonCard,ChatThread,LogPanel,Timeline,GateModal,NewRequest,Rename}.tsx
    src/ui/markdown.ts     renderMarkdown() tự viết (CR-02)
    src/mock/mockState.ts  ?mock=overview|walk|gate (dữ liệu giả cho QC chụp ảnh, giống mock3d)
    src/**/*.test.ts       vitest: route, director, markdown
    scripts/shoot.mjs      chụp ảnh + đo fps (playwright-core, Chrome GPU)
    dist/                  bản build – COMMIT vào git (mục 14)
  tests/test_reader.py     unit: đọc tăng dần, xoay vòng, dòng dở
  tests/test_golden.py     chạy mọi case trong tests/golden/
  tests/golden_project.py  project(state) -> dạng so sánh (mục 10.2)
  tests/golden/G01…G09/    fixture (mục 10.3)
  team.default.json        tên mặc định (commit)
  team.json                bản người dùng (gitignore; server tự tạo khi đổi tên lần đầu)
  .gitignore               + inbox.jsonl, .inbox_cursor.json, tools/, team.json
~/.claude/skills/rd-office/SKILL.md   (CR-07, ngoài repo)
```
`prototype/server_draft.py` giữ nguyên để tham khảo, **không import**.

### 3.2 Luồng
1. **Thu thập** (có sẵn): hook.py ghi 1 dòng mỗi sự kiện vào `events.jsonl`.
2. **Đọc tăng dần** (`EventStore.refresh()`, gọi đầu mỗi request `/api/state`, tối đa 1 lần/giây): `IncrementalJsonlReader` trả về các dòng mới hoàn chỉnh. Mỗi dòng được parse JSON và bỏ sự kiện thiếu `ts`, rồi append vào `EventStore.events`.
3. **Dựng trạng thái** (`build_state`): sắp xếp ổn định theo `ts`, rồi chạy một lượt qua sự kiện để dựng runs/sessions/lead/chat-ack. Sau đó gán feature, đọc STATUS, tính phòng, chốt, hồ sơ, cảnh báo, nhật ký, token và tin inbox. Kết quả cache 1 giây theo khóa `(feature, session, len(events), sig STATUS, sig inbox, int(now))`.
4. **HTTP** trả JSON. Giao diện `web/dist` poll `/api/state` mỗi 2 s (tab ẩn: 10 s; lỗi mạng: 5 s). `director.ts` so `prev.board` với `next.board` để sinh hoạt ảnh, cảnh 3D vẽ lại, lớp HTML cập nhật panel.
5. **Thao tác PM**: `POST /api/inbox`, server kiểm tra hợp lệ rồi append 1 dòng `inbox.jsonl` (có khóa). watch_inbox.py (do Monitor của Team Lead chạy) in dòng `[RD-INBOX] …`. Team Lead chạy `--ack <id>`, sự kiện PreToolUse Bash có id được ghi lại, và giao diện suy ra "đã nhận". Stop kế tiếp của phiên đó được hiểu là "đã trả lời".

## 4. Tái sử dụng
| Thành phần có sẵn | File/hàm | Cách dùng |
|---|---|---|
| Hook thu sự kiện | `hook.py` | Dùng nguyên logic, chỉ thêm trường (CR-05, T-01) |
| Bảng mô tả tool | `prototype/server_draft.py: describe()` | Chép sang `rdoffice/describe.py` rồi mở rộng: SendMessage, Monitor, ToolSearch, Skill, PermissionRequest; bỏ SubagentHandback khỏi nhật ký |
| Khung HTTP | `server_draft.py: Handler._send`, `log_message` câm, `Cache-Control: no-store`, argparse + `webbrowser` Timer | Chép và mở rộng route, kiểm tra Host/Origin |
| Ý tưởng dedupe token | `server_draft.py: transcript_usage()` | Viết lại: tách 2 số (BR-13), chia theo lượt, bỏ fallback `id(m)` (sai) |
| Parse STATUS | `server_draft.py: read_status()` | Viết lại theo quy tắc mục 6.4 |
| **Loại bỏ** | `load_events()` đọc lại toàn file mỗi lần (vi phạm BR-16); khóa agent theo `agent_id` (sai BR-09); chọn theo session thay vì feature; `e["ts"]` gây KeyError; token chỉ có sau Stop; regex feature chỉ trên `file_path` | — |
| Cảnh 3D (CR-09, **CR-14**) | Toàn bộ `D:\Vinh\team-office\src\scene\*` (Office, Building, Furniture, Outdoors/Traffic, Lighting, sky, materials, textures, Merge, Block, CameraRig, People, RoomLabels, dynamic) + `sim/layout.ts`, `types.ts`, `time.ts`, `store.ts`, `ui/StageOverlay.tsx`, `ui/stages.ts`, `styles.css` | **Chép gần nguyên** (CR-14); chỉ đổi theo bảng mục 9.0. Bản đã đổi nằm trong `mock3d/src` |
| Nhân vật low-poly | `team-office/src/scene/People.tsx` (`Person`, rig, tư thế walk/type/sitIdle) | Chép phần rig + tư thế; bỏ xe máy, bỏ sim thời gian |
| Camera | `team-office/src/scene/CameraRig.tsx` (`CameraControls`, `lookFrom`) | Chép, thay bảng `VIEWS` (mục 9.2) |
| Tường/sàn | `team-office/src/scene/Building.tsx` (`OuterWall`, `GlassWall`, `solidIntervals`) | Chép, thay `WALLS` theo mục 9.2 |
| Đi theo làn | `team-office/src/sim/nav.ts` (ý tưởng anchor + entry) | Viết lại gọn trong `layout.ts: route()` (đã có ở mock3d) |
| Script chụp/đo | `team-office/scripts/shot.mjs`, `fps.mjs` | Dựa vào để viết `web/scripts/shoot.mjs` (đã có ở mock3d) |
| **Không dùng** từ team-office | `sim/world.ts`, `workflow.ts`, `schedule.ts`, `nav.ts`, `rng.ts`, `config/schedule.ts`, `ui/TimeBar`, `ui/Timeline`, `ui/panels/*`, `ui/where.ts`, `ui/describe.tsx`, Google Fonts | Là mô phỏng lịch ngày; Phòng R&D chỉ chuyển động theo sự kiện thật (CR-14) |
| `IncrementalJsonlReader` | `rdoffice/jsonl_reader.py` (mới) | Dùng chung cho events, transcript (tokens.py), inbox (inbox.py) và watch_inbox.py |

## 5. Mapping Business Rule / Change request
| ID | Mô tả ngắn | Xử lý ở | Loại | Test |
|---|---|---|---|---|
| BR-01 | 8 vai, thứ tự theo số trong agent_type | `state.py: ROLE_RE=^rd-(\d)-`, `ROLES` (mục 9.2) | Luật | G01 |
| BR-02 | Đang làm = Start…Stop cùng agent_id | `state.py: _apply_event` (mục 6.1) | Luật | G01, G02 |
| BR-03 | Thời lượng = Stop−Start hoặc now−Start | `state.py: run.duration_s` | Luật | G01, G04 |
| BR-04 | Có agent_id = subagent, không có = phiên chính | `state.py: _actor()` | Luật | G06, G07 |
| BR-05 | Tool đang chạy = Pre chưa có Post | `state.py: current_tool` (mục 6.1) | Luật | G04 |
| BR-06 | Nối Agent tool_use_id ↔ agentId ↔ SubagentStart | `state.py: launches` | Luật | G01, G06 |
| BR-07 | async_launched không phải xong | `state.py`: chỉ dùng Post Agent để lấy desc | Luật | G01 |
| BR-08 | 2 vai cùng đang làm → cảnh báo (**trong 1 feature**, CR-13) | `state.py: warnings.parallel_roles`, `build_board` (mục 6.7) | Luật | G03, G10 |
| BR-09 | Nhiều lượt, không đè | `run_id=agent_id#k`, `round` theo (feature, vai) | Luật | G01, G06 |
| BR-10 | Vai 4 "bỏ qua" theo STATUS | `status_md.py: norm_state` → `skipped` | Luật | G02 (STATUS alpha) |
| BR-11 | 3 chốt ⛔ ở phòng PM, lấy từ STATUS | `status_md.py` gates + `state.py: gates/gate_box` | Luật | G01, G07 |
| BR-12 | Feature từ `docs/rd/<f>/` hoặc STATUS | `state.py: _mentions()` (mục 6.3) | Luật | G02 |
| BR-13 | Token mới / token đọc cache, dedupe message.id, model | `tokens.py` (mục 6.5) | Luật | G08 |
| BR-14 | 127.0.0.1, tự cập nhật, không ra ngoài | `server.py` bind + kiểm Host; `web/src/api/poll.ts` | Luật | AC-01, AC-06 |
| BR-15 | **(sửa theo CR-08)** Chỉ ghi `inbox.jsonl` và `team.json` | `inbox.py: append_message` và `team.py: save_team` là 2 hàm ghi file duy nhất | Luật | AC-07, AC-21 |
| BR-16 | Chịu xoay vòng, dòng dở | `jsonl_reader.py` (mục 6.2) | Luật | G05, test_reader |
| BR-17 | Không tốn token | Không import/HTTP ra ngoài; grep kiểm tra | Luật | AC-08 |
| BR-18 | Hình ảnh trình diễn: văn phòng 3D, đèn bàn, dấu XONG, hồ sơ di chuyển | `web/src/scene/*`, `web/src/anim/director.ts` (mục 9) | UI | AC-11, AC-23, AC-24 |
| BR-19 | Chat → inbox → Monitor | `inbox.py`, `watch_inbox.py`, `/api/inbox` | Luật | G07, AC-09 |
| BR-20 | Trả lời = Stop.last_assistant_message | `inbox.py: message_status` | Luật | G07 |
| BR-21 | Trạng thái tin đã gửi/đã nhận/đã trả lời | `inbox.py: message_status` (mục 6.6) | Luật | G07 |
| BR-22 | Khung duyệt ở phòng PM khi ⛔ | `state.py: gate_box` + `web/src/ui/GateModal.tsx` | Luật/UI | G07, AC-10 |
| BR-23 | Duyệt chỉ hiệu lực khi STATUS đổi | `gate_box.pending_approve_id`; dashboard không ghi STATUS | Luật | G07 |
| CR-01 | Nút "Yêu cầu mới" → kind=new_request | `inbox.py` validate + `web/src/ui/NewRequest.tsx` | Luật/UI | AC-15 |
| CR-02 | Viewer Markdown trong khung duyệt | `/api/doc`, `/doc/…png`, `web/src/ui/markdown.ts` | Luật/UI | AC-12, AC-16 |
| CR-03 | Chi tiết phòng + "Làm lại"/"Dừng" | `run.files/tool_counts`, `room.outputs`; kind=redo/stop | Luật/UI | G01, AC-17 |
| CR-04 | Chờ cấp quyền | `state.py: waiting_perm` (mục 6.1) | Luật | G09 |
| CR-05 | hook.py 4000 ký tự + trường mới | `hook.py` | Luật | AC-18 |
| CR-06 | Tiêu đề tab + favicon chấm đỏ | `web/src/App.tsx: updateAttention()` | UI | AC-19 |
| CR-07 | Skill `/rd-office` | `~/.claude/skills/rd-office/SKILL.md` (mục 8.3) | Tài liệu | AC-20 |
| CR-08 | Tên hiển thị là người, đổi được trên giao diện | `rdoffice/team.py`, `PUT /api/team`, `web/src/ui/Rename.tsx` (mục 7.4, 9.9) | Luật/UI | AC-21, AC-22 |
| CR-09 | Giao diện 3D đi lại (team-office) | `web/` (mục 3.1, 9), `server.py` phục vụ `web/dist` (mục 7.2) | UI | AC-11, AC-23, AC-24, AC-27, AC-28 |
| CR-10 | Toàn tiếng Việt, dấu "XONG", tiêu đề "Phòng R&D" | `web/src/*`; bỏ `rooms[].name_jp` (mục 9.8) | UI | AC-25 |
| CR-11 | ~~3 phòng (PM/Test/chung)~~ — **bị CR-12 thay thế** | — | — | — |
| CR-12 | 2 khu: phòng PM + phòng chung; Thẻ người 2 tab (Trạng thái/Chat theo người) | mục 9.2, 9.5; inbox `role` (mục 6.6) | UI/Luật | AC-17, AC-29 |
| CR-13 | Nhiều feature song song, xếp hàng chờ người bận | `state.py: build_board` (mục 6.7, 7.5), `director.ts`, `Folder.tsx` | Luật/UI | G10, AC-26 |
| CR-14 | Cảnh team-office gần nguyên, chỉ đổi phòng; UI phong cách team-office; fps ≥ 35 | mục 9.0; `mock3d/src` (RdWorld, RdLayer) | UI | AC-11, AC-23 |

## 6. Luật xử lý xác định (không có tầng AI)
Không có fuzzy và không có AI. Khi dữ liệu thiếu, giao diện hiển thị "không rõ" (A-05).

### 6.1 Máy trạng thái lượt chạy (run)
Hằng số: `STALE_SEC = 1800` (tham số `--stale-min`), `ROLE_RE = r"^rd-(\d)-"`.
Actor của sự kiện: có `agent_id` thì là subagent `agent_id`, không có thì là `main:<session_id>` (BR-04). Sự kiện có agent_id nhưng `agent_type` không khớp ROLE_RE thì **bỏ qua toàn bộ**, trừ khi agent_id đó đã có run rd (sự kiện tool có thể thiếu agent_type).

Duyệt sự kiện đã sắp xếp theo `ts`:
| Sự kiện | Điều kiện | Hành động |
|---|---|---|
| PreToolUse `Agent` (main) | `tool_input.subagent_type` khớp ROLE_RE | `launches[tool_use_id] = {desc, prompt, ts}` |
| PostToolUse `Agent` (main) | có `tool_response.agentId` | `agent_launch[agentId] = launches[tool_use_id]`. Không đổi trạng thái (BR-07) |
| PreToolUse `SendMessage` (main) | — | Ghi nhận `last_sendmessage_ts[session]` (desc lượt nối tiếp) |
| SubagentStart | agent_type khớp | Tạo run mới `k = số run cũ của agent_id + 1`, `status=running`, `start=ts`, `desc` = launch.desc nếu k=1 có launch, ngược lại "Tiếp tục theo tin nhắn Team Lead" |
| Pre/PostToolUse có agent_id | chưa có run mở | Tạo run với `start=ts`, `start_inferred=true` |
| PreToolUse (actor bất kỳ) | — | `last_pre[actor] = {tool_use_id, name, text=describe(), ts}`; `tools+=1`; tăng `tool_counts[name]`; thêm `file_path` vào `files` (tối đa 50, đường dẫn tương đối với root nếu được) |
| PostToolUse | — | Nếu `tool_use_id == last_pre[actor].tool_use_id` thì đóng tool (`current_tool=null`) |
| PermissionRequest, hoặc Notification có `notification_type == "permission_prompt"` | — | Actor = agent_id nếu có. Không có agent_id thì lấy run đang mở có `last_pre.name == tool_name` mới nhất, nếu không có thì main. Ghi `waiting_perm = {tool_name, message, ts}` |
| Bất kỳ sự kiện nào của actor, ts > waiting_perm.ts | trừ chính PermissionRequest/Notification | Xóa `waiting_perm` (CR-04) |
| SubagentStop | có run mở của agent_id | `end=ts`, `status=done`, `end_source="stop"` |
| SubagentStop | không có run mở | Tạo run `start=end=ts`, `start_inferred=true`, done |
| UserPromptSubmit (main) | `classify_prompt()=="handback"`, id từ `<agent-message from="(\w+)">` | Nếu run của id đang mở thì `end=ts`, `end_source="handback"` (dự phòng R-02) |
| Stop (main) | — | `lead.last_stop = {ts, text}` |
| mọi sự kiện có actor | — | `last_event_ts[actor] = ts` |

Mọi sự kiện của run cập nhật `run.last_event_ts`.

**Trạng thái hiển thị của run** (tính lúc build, theo `now`):
`done` nếu có end. Ngược lại, `stale` nếu `now − last_event_ts > STALE_SEC`. Ngược lại, `waiting_perm` nếu actor có `waiting_perm`. Ngược lại `running`.
`duration_s = (end or now) − start`. `current_tool = last_pre` nếu chưa đóng và run chưa done (BR-05; tool lỗi không có Post sẽ tự bị thay khi tool kế tiếp bắt đầu).
`round` = thứ tự 1..n của run theo `start` trong cùng (feature, role).

**classify_prompt(p)**: nếu `p.startswith("<agent-message")` và `"[Subagent hand-back]" in p` thì `handback`. Nếu `p.startswith("<")` và tag nằm trong {`agent-message`, `task-notification`, `system-reminder`, `command-`…} thì `system`. Còn lại là `pm`.

**Team Lead (lead)** của feature = session có sự kiện main mới nhất trong các session của feature:
`waiting_perm` nếu main có waiting_perm. Ngược lại, `idle` nếu `now − last_main_ts > STALE_SEC`. Ngược lại, `waiting_pm` nếu sự kiện main cuối là `Stop`. Ngược lại `working`. `activity` = text của PreToolUse main cuối.

### 6.2 Đọc log tăng dần (BR-16) – `IncrementalJsonlReader(path, old_path=None)`
Trạng thái: `offset`, `ino` (`os.stat().st_ino`, NTFS có hỗ trợ), `buf` (bytes dở).
`read_new() -> list[bytes line]`:
1. `stat` file. Nếu file không tồn tại thì trả `[]` và giữ trạng thái; lần sau thấy file mới thì coi là xoay vòng.
2. **Phát hiện xoay vòng**: `st.st_ino != ino` hoặc `st.st_size < offset`.
   - Nếu `old_path` tồn tại và `stat(old_path).st_ino == ino`, file cũ đã bị đổi tên thành `.old`. Đọc phần còn lại của `.old` từ `offset` (cộng `buf`), sau đó đọc file mới từ 0.
   - Ngược lại đọc file mới từ 0 và tăng `rotations_unmatched`.
3. Mở `rb`, `seek(offset)`, đọc tới EOF. Nối `buf + data`, tách theo `b"\n"`. Phần sau `\n` cuối giữ lại trong `buf`, không parse (dòng ghi dở). `offset += len(data)`.
4. Mỗi dòng hoàn chỉnh: `decode("utf-8", "replace")`, `strip()`; dòng rỗng thì bỏ qua. Việc parse JSON do bên gọi làm; lỗi parse làm tăng `bad_lines` và bỏ dòng.
- **Lần đầu** (EventStore): đọc `.old` toàn bộ (nếu có, phục vụ lịch sử Q-03) rồi đọc `events.jsonl` từ 0.
- Không giữ handle mở giữa các lần đọc, để hook vẫn `os.replace` được trên Windows.
- Bộ nhớ: giữ dict sự kiện đã parse (≤ 2×20 MB log, khoảng 70k sự kiện). Chấp nhận được (AC-05).

### 6.3 Feature & session (BR-12, Q-01)
- **Root**: `--root` (lặp được, mặc định thư mục chứa server.py). Thêm root tự phát hiện từ đường dẫn tuyệt đối trong `file_path`/`path` theo regex `(?i)^([a-z]:[\\/].*?)[\\/]docs[\\/]rd[\\/][^\\/]+[\\/]`, với điều kiện `<root>/docs/rd` tồn tại.
- **Feature đã biết** = thư mục `<root>/docs/rd/<f>/` có `STATUS.md`. Trùng tên giữa 2 root thì root khai báo trước thắng, kèm cảnh báo `feature_name_conflict`.
- **Mention** của một sự kiện là tập feature đã biết tìm được trong các chuỗi `tool_input.{file_path,path,command,pattern,description,prompt}` và `prompt` của sự kiện. Dùng 2 regex: `docs[\\/]+rd[\\/]+([A-Za-z0-9][\w.-]*)` và (chỉ với Agent) ``feature[^\w\n]{0,4}`?([a-z0-9][a-z0-9-]+)``. Chỉ nhận tên nằm trong tập đã biết.
- **Feature của run**, theo ưu tiên: (1) mention trong launch (Agent description/prompt); (2) lượt trước của cùng agent_id; (3) mention đầu tiên trong sự kiện của chính run; (4) "feature hiện tại" của session lúc start = mention gần nhất trước start trong session đó; (5) `null`, rơi vào mục "Không rõ feature".
- **Session của feature** = session có run thuộc feature, hoặc có mention feature.
- `last_activity(f) = max(ts mention cuối, mtime STATUS.md)`. **Mặc định** chọn feature có `last_activity` lớn nhất. Query `?feature=` ghi đè. `?session=` lọc run/log theo session (tùy chọn).

### 6.4 Parse STATUS.md (`status_md.parse_status(path)`)
- Đọc `utf-8-sig`, cache theo `(mtime_ns, size)`. Lỗi đọc thì trả `None` và cảnh báo `status_missing`.
- Dòng đầu (`- Branch:`, `- Bước hiện tại:`, `- Bước tiếp theo:`) lấy bằng regex `^\s*-\s*<khóa>\s*:\s*(.+)$`.
- Dòng bảng: dòng bắt đầu bằng `|`, tách bằng `|` (bỏ ô rỗng đầu/cuối), strip. Bỏ dòng tiêu đề (ô 1 == "Bước") và dòng phân cách (chỉ gồm `-:` và khoảng trắng). Thiếu ô thì gán "".
- `step` là chữ số thì `kind="role"`, `role=int`. `step` chứa "⛔" thì `kind="gate"`, `gate=1,2,3…` theo thứ tự xuất hiện. Dòng khác bỏ qua.
- `norm_state(raw)`, xét theo thứ tự: chứa "bỏ qua" → `skipped`; "✅" → `done`; "⏳" → `running`; "❌" hoặc `\bFAIL\b` → `failed`; rỗng hoặc bắt đầu "chưa" → `todo`; còn lại → `other`. Giữ nguyên `state_raw`.
- `verdict` = `PASS`/`FAIL` nếu ô trạng thái hoặc ghi chú chứa từ đó (từ cuối cùng xuất hiện), ngược lại `null`.
- `active_gate`: nếu "⛔" có trong "Bước hiện tại" thì lấy gate đầu tiên có state ≠ done, ngược lại `null`.
- File cần duyệt của gate: theo từ khóa trong ô Vai ("requirement" → `01_requirement.md`, "thiết kế" → `02_spec.md`, "deploy" → `08_deploy.md`). Không khớp thì dùng theo chỉ số 1/2/3. Chỉ trả file đang tồn tại.

### 6.5 Token (BR-13) – `tokens.TokenReader`
- Đường dẫn transcript của run: `agent_transcript_path` của SubagentStop nếu có. Nếu không thì suy từ `transcript_path` của sự kiện thuộc run: `splitext(tp)[0] + /subagents/agent-<agent_id>.jsonl`. **Chỉ đọc** khi realpath nằm trong một `transcript_roots` (mặc định `~/.claude/projects`; test truyền thư mục case).
- Mỗi path có 1 `IncrementalJsonlReader` và danh sách `entries` (đọc tăng dần, nên lượt đang chạy cũng cập nhật token). Với dòng có `message.usage` và `message.id` chưa gặp, thêm `{ts: parse ISO timestamp → epoch, new: input+cache_creation+output, cache_read, model}`. Dòng không có `message.id` thì bỏ.
- Token của run = tổng `entries` có `start−2 ≤ ts ≤ (end or now)+2`. `model` = model của entry cuối trong cửa sổ, `models` = tập model. Kết quả `{new, cache_read, model, models, messages}`. Không đọc được thì `null`, giao diện hiện "—".

### 6.6 Hộp thư (BR-19..23, Q-10, CR-01/02/03)
**Dòng `inbox.jsonl`** (UTF-8, `ensure_ascii=False`, 1 dòng/tin):
```json
{"v":1,"id":"m261129221005-a3f9","ts":1795964712.123,"source":"dashboard",
 "kind":"approve","feature":"rd-office-dashboard","session_id":"8308168a-…",
 "role":null,"gate":2,"gate_label":"Duyệt thiết kế",
 "text":"Duyệt. Lưu ý: giữ font hệ thống.",
 "title":null,"attachments":[],"feature_suggest":null}
```
- `id = "m" + strftime("%y%m%d%H%M%S", local) + "-" + secrets.token_hex(2)`, regex `m\d{12}-[0-9a-f]{4}`.
- `kind` và luật hợp lệ (server trả 400 kèm `{"error": "..."}` nếu sai):

| kind | Bắt buộc | Ghi chú |
|---|---|---|
| `chat` | text 1..4000 | `role` tùy chọn (khi bấm từ phòng) |
| `new_request` (CR-01) | `title` 1..120, `text` (mô tả) 1..8000 | `attachments` ≤ 5 chuỗi đường dẫn ≤ 300 ký tự (không kiểm tồn tại, không đọc). `feature_suggest` khớp `^[a-z0-9]+(-[a-z0-9]+)*$` hoặc null. `feature` = null |
| `approve` | `feature`, `gate` = active_gate hiện tại | `text` tùy chọn (≤ 4000) |
| `feedback` | `feature`, `text` 1..4000 | `gate` = active_gate nếu có (CR-02: góp ý bắt buộc có nội dung) |
| `redo` (CR-03) | `feature`, `role` `rd-N-…` hợp lệ, `text` (lý do) 1..4000 | |
| `stop` (CR-03) | `feature`, `role` | `text` tùy chọn |

- **Q-10 (chốt)**: tin gắn `feature` đang chọn. Riêng `new_request` có feature null; `chat` được bỏ chọn feature để thành chat chung. `session_id` = session của lead (mục 6.1) nếu biết.
- `append_message()`: lấy `threading.Lock`, mở `"a"` utf-8, ghi đúng 1 lần `json.dumps(...) + "\n"`, flush. Body POST tối đa 16 KB.

**Trạng thái tin** – `message_status(msg, main_events)` (chỉ dựa trên file có sẵn):
- `received`: có sự kiện main (không agent_id) với `ts ≥ msg.ts − 1`, là `PreToolUse` có `tool_input.command` chứa `msg.id`, **hoặc** `UserPromptSubmit` có `prompt` chứa `msg.id`. Lấy sự kiện sớm nhất làm `received_ts`, `received_session`.
- `replied`: có `Stop` đầu tiên cùng `received_session` với `ts > received_ts`. `reply = {ts, text: last_assistant_message, truncated: text.endswith("…")}`.
- Ngược lại là `sent`. Nếu là `sent` và `watcher_alive == false` thì giao diện thêm chú thích "Team Lead chưa bật theo dõi hộp thư".
- `watcher_alive = now − cursor.heartbeat ≤ 15` (đọc `.inbox_cursor.json`, hỏng/thiếu thì false).
- Danh sách chat trả về: tin có `feature` = feature đang chọn hoặc null, 50 tin cuối.
- **gate_box.pending_approve_id** = id tin `approve` mới nhất có cùng feature + gate, khi gate đó trong STATUS vẫn chưa `done` và tin chưa `replied`. Khác null thì nút Duyệt bị khóa, hiện "Đã gửi duyệt – chờ Team Lead xác nhận" (R-05). Khi Team Lead đã trả lời mà STATUS chưa ✅ thì mở khóa lại.

### 6.7 Nhiều feature song song (CR-13) – `state.py: build_board(now)`
Quy tắc quy trình (Team Lead áp dụng): trong 1 feature vẫn mỗi lúc 1 vai; khác feature được chạy song song, **tối đa 2**; mỗi vai chỉ làm 1 việc một lúc, feature cần vai đang bận thì xếp hàng. Dashboard chỉ **hiển thị** các quy tắc này và cảnh báo khi bị vi phạm.
- **Feature của lượt**: giữ cơ chế mục 6.3. Không xác định được thì `feature = null`, hiển thị "không rõ" và đếm vào `unassigned_runs`.
- **Feature đang hoạt động** = có lượt `running`/`waiting_perm`/`stale`, **hoặc** STATUS chưa hoàn tất. STATUS hoàn tất là khi mọi dòng role và gate đều `done`/`skipped` hoặc "Bước hiện tại" bắt đầu bằng "Hoàn tất"/"Xong". Feature đã hoàn tất mà không còn lượt chạy thì không hiện hồ sơ trong cảnh.
- **Vai cần tiếp theo của feature F** (`need_role`), xét theo thứ tự:
  - F có lượt chạy → role của lượt đó.
  - "Bước hiện tại" chứa "⛔" → `gate`.
  - "Bước hiện tại" bắt đầu bằng số n (regex `^\s*(\d)`) mà dòng role n chưa `done`/`skipped` → n.
  - Ngược lại `null`.
- **Trạng thái feature** `state` (xét theo thứ tự):
  - `running`: có lượt `running`/`waiting_perm`.
  - `stale`: chỉ có lượt `stale`.
  - `gate`: `need_role == gate`.
  - `queued`: `need_role = n` và vai n đang chạy lượt của **feature khác**.
  - `ready`: `need_role = n`, vai n rảnh (chờ Team Lead giao).
  - `idle`: còn lại.
- **Vị trí hồ sơ** `folder`:
  - `running`/`stale` → `{"at": "desk-<role>", "waiting": false}`.
  - `gate` → `{"at": "pm"}`.
  - `queued` → `{"at": "desk-<n>", "waiting": true, "since": ts}`. `since` = `end` của lượt gần nhất của F, hoặc mtime STATUS nếu F chưa có lượt nào.
  - `ready`/`idle` → `{"at": "lead"}`.
- **Người** `people[role]`:
  - `status` theo ưu tiên: `waiting_perm` > `running` > `stale` > `done` (lượt gần nhất xong và đang rảnh) > `skipped` (mọi feature hoạt động đều ghi vai này "bỏ qua") > `idle`.
  - `doing` = lượt đang chạy (feature, run_id, tool, since).
  - `queue` = các feature `queued` chờ vai này, sắp theo `since`.
  - `last_done` = feature + verdict của lượt xong gần nhất.
- **Cảnh báo** (sửa BR-08):
  - `parallel_roles` chỉ xét **trong 1 feature**: feature có ≥ 2 vai đang `running`/`waiting_perm`.
  - `too_many_features`: > 2 feature có lượt đang chạy cùng lúc.
  - `role_double_booked`: một vai có ≥ 2 lượt `running`/`waiting_perm` đồng thời, dù cùng hay khác feature.
  - `stale`, `no_log`, `status_missing`, `bad_lines`, `feature_name_conflict`: như v1.
- Ký hiệu feature (`sym`): ● ▲ ■ ◆ gán theo thứ tự `first_seen` tăng dần của các feature hoạt động; quá 4 thì lặp lại kèm số.

## 7. Dữ liệu & API
- DB: không có. Không đổi schema file nào ngoài hook.py (CR-05, chỉ **thêm** trường; dòng cũ vẫn đọc được).
- Audit trail: `inbox.jsonl` giữ mọi thao tác PM (không xóa). Sự kiện ack/Stop nằm trong `events.jsonl`. Hai nguồn này đủ để truy vết ai gửi gì, Team Lead nhận lúc nào, trả lời gì.

### 7.1 `GET /api/state?feature=<f>&session=<sid>`
```json
{
 "v": 1, "now": 1795964700.0,
 "server": {"log": "D:\\Vinh\\ai-agent\\events.jsonl", "events_total": 101, "bad_lines": 0,
            "rotations": 0, "roots": ["D:\\Vinh\\ai-agent"]},
 "features": [{"name": "rd-office-dashboard", "root": "D:\\Vinh\\ai-agent", "last_activity": 1795964695.2,
               "current": "2 – Architect"}],
 "sessions": [{"id": "8308168a-…", "short": "8308168a", "cwd": "C:\\Users\\admin", "last_ts": 1795964697.1,
               "features": ["rd-office-dashboard"]}],
 "selected": {"feature": "rd-office-dashboard", "session": null},
 "status": {"path": "…\\STATUS.md", "branch": "feature/rd-office-dashboard", "current": "2 – Architect",
            "next": "⛔ User duyệt thiết kế", "active_gate": null,
            "rows": [{"step": "1", "kind": "role", "role": 1, "label": "BrSE/BA", "state": "done",
                      "state_raw": "✅ xong (bản 2 theo góp ý PM)", "date": "2026-11-29", "note": "23 BR…", "verdict": null},
                     {"step": "⛔", "kind": "gate", "gate": 1, "label": "Duyệt requirement", "state": "done", "…": "…"}]},
 "rooms": [{"role": 1, "agent_type": "rd-1-brse-ba", "title": "BA",
            "status": "done", "status_source": "events", "verdict": null,
            "outputs": [{"name": "01_requirement.md", "url": "/api/doc?feature=rd-office-dashboard&path=01_requirement.md"}],
            "runs": [{"run_id": "a8df43bc3d0d0c9a8#1", "agent_id": "a8df43bc3d0d0c9a8", "session": "8308168a-…",
                      "round": 1, "desc": "Bước 1 BA: dashboard RD Office", "start": 1795964062.99, "end": 1795964112.0,
                      "start_inferred": false, "end_source": "stop", "status": "done", "duration_s": 49.0,
                      "last_event_ts": 1795964112.0, "tools": 9, "tool_counts": {"Read": 3, "Write": 1},
                      "files": ["docs/rd/rd-office-dashboard/01_requirement.md"], "current_tool": null,
                      "activity": "Viết 01_requirement.md", "waiting_perm": null,
                      "tokens": {"new": 61234, "cache_read": 120345, "model": "claude-sonnet-5-5",
                                 "models": ["claude-sonnet-5-5"], "messages": 14}}]}],
 "gates": [{"index": 1, "label": "Duyệt requirement", "state": "done", "date": "2026-11-29", "active": false}],
 "gate_box": null,
 "lead": {"session": "8308168a-…", "state": "working", "activity": "Giao việc: Bước 2 Architect…",
          "since": 1795964687.6, "waiting_perm": null},
 "folder": {"at": "room-2", "feature": "rd-office-dashboard"},
 "attention": [],
 "warnings": [],
 "log": [{"ts": 1795964689.9, "who": "rd-2-architect", "role": 2, "kind": "tool",
          "text": "Read pipeline and spec template skills", "detail": null}],
 "team": {"rd-1-brse-ba": {"name": "Linh"}, "…": "…", "lead": {"name": "Claude"}, "pm": {"name": "PM"}},
 "unassigned_runs": 0,
 "chat": {"watcher_alive": false, "watcher_seen": null,
          "messages": [{"id": "m…", "ts": 0, "kind": "chat", "feature": "…", "role": null, "gate": null,
                        "title": null, "text": "…", "status": "sent", "received_ts": null, "reply": null}]}
}
```
Quy tắc trường:
- `rooms`: luôn đủ 8 phần tử theo role 1..8. `status`, xét theo thứ tự: có run `waiting_perm` → `waiting_perm`; có run `running` → `running`; run cuối `stale` → `stale`; STATUS row `skipped` → `skipped`; run cuối `done` → `done` (source `events`); STATUS `done` → `done` (source `status`, cho lượt trước khi bật hook/đã xoay vòng); STATUS `running` → `assigned` (source `status`); còn lại `idle`. Run lọc theo feature (và session nếu có). Run cũ hơn được sắp tăng theo `start`.
- `outputs` (CR-03): file `0N_*.md` trong thư mục feature, với N = role (gồm cả `_r2`), sắp theo tên.
- `gate_box` (khi `active_gate` khác null): `{"index", "label", "files": [{"name", "url"}], "summary": text Stop cuối của lead (≤ 4000), "summary_ts", "pending_approve_id"}`.
- `folder.at`, xét theo thứ tự: `room-N` của run running/waiting_perm/stale có `start` mới nhất; `pm` nếu có active_gate; còn lại `lead`.
- `attention` (CR-06): `["gate"]` nếu active_gate; thêm `"permission"` nếu có room hoặc lead `waiting_perm`.
- `warnings[]`: `{"code", "text", "roles"?}` với code ∈ `parallel_roles` (≥ 2 room `running`/`waiting_perm` trong feature, BR-08, không che giấu); `stale` (roles có run stale); `no_log` (chưa có events.jsonl); `status_missing`; `feature_name_conflict`; `bad_lines` (khi > 0, chỉ thông tin).
- `log`: tối đa 200 mục mới nhất (UI hiện mới nhất trước). Gồm sự kiện của run thuộc feature, và sự kiện main của session thuộc feature trong khoảng session đang làm feature đó (feature hiện tại của session = f). `kind` ∈ `start|stop|tool|pm|handback|perm|reply`. Bỏ PostToolUse, `SubagentHandback`, `ToolSearch`. `detail` = prompt hoặc nội dung đầy đủ (Q-04: UI ẩn, bấm mới mở), cắt 1000 ký tự.

### 7.2 Endpoint khác
| Method/Path | Trả | Ghi chú |
|---|---|---|
| `GET /`, `/assets/<file>` | `web/dist/index.html`, `web/dist/assets/*` | Chỉ phục vụ file trong `web/dist` (realpath + commonpath). Content-Type theo đuôi (`.js` → `text/javascript`, `.css`, `.svg`, `.png`). `index.html` gửi `no-store`, assets có hash gửi `max-age=31536000`. Thiếu `web/dist` thì trả trang chữ: "Chưa build giao diện: cd web && npm ci && npm run build" |
| `GET /api/health` | `{"app":"rd-office","v":1,"pid":…}` | Skill CR-07 dùng để kiểm tra server đã chạy |
| `POST /api/inbox` | 201 `{"id","ts"}` hoặc 400/403/413 | Body JSON theo mục 6.6 (server tự điền id, ts, v, source, session_id) |
| `GET /api/doc?feature=f&path=p` | `{"feature","path","text","mtime"}` | `p` khớp `^(?:[\w.-]+\.md|diagrams/[\w.-]+\.(?:md|puml))$`, ≤ 2 MB, đọc utf-8 replace |
| `GET /doc/<f>/diagrams/<name>.png` | ảnh PNG | `<name>` khớp `[\w.-]+`, ≤ 10 MB |

Bảo mật cho mọi route:
- Header `Host` phải ∈ {`127.0.0.1:<port>`, `localhost:<port>`}, ngược lại 403 (chống DNS rebinding).
- POST bắt buộc có `Origin` khớp một trong hai origin đó và `Content-Type: application/json`, ngược lại 403/415.
- Đường dẫn doc: ghép rồi `realpath`, kiểm `os.path.commonpath([p, feature_dir]) == feature_dir`, ngược lại 404. Feature phải nằm trong tập đã biết.
- Mọi lỗi nội bộ trả 500 `{"error": "…"}` (không có stacktrace), và in stacktrace ra console server.

### 7.4 Tên hiển thị – `team.json` & `PUT /api/team` (CR-08)
- Khóa: `rd-1-brse-ba` … `rd-8-devops` (đúng `agent_type` thật; Dev lấy từ `ROLES` trong `state.py`), cộng `lead`, `pm`. Giá trị `{"name": "Minh"}`; object để ngỏ thêm trường sau, server **giữ nguyên** trường lạ khi ghi lại.
- Mặc định (`team.default.json`, commit): rd-1 Linh, rd-2 Khánh, rd-3 Minh, rd-4 Hải, rd-5 Phương, rd-6 Thảo, rd-7 An, rd-8 Quân, lead "Claude", pm "PM".
- `load_team()`: đọc `team.default.json`, rồi phủ `team.json` nếu có. Khóa thiếu/sai kiểu/tên không hợp lệ → dùng mặc định cho khóa đó; `team.json` hỏng JSON → bỏ qua toàn bộ, dùng mặc định, thêm warning `team_invalid` (chỉ thông tin). Không bao giờ làm server chết. Đọc theo mtime (file nhỏ).
- `PUT /api/team`, body `{"role": "<khóa>", "name": "<tên>"}` → 200 `{"team": {...}}`. `role` ngoài 10 khóa → 400. `name` sau `strip()` phải 1–24 ký tự, không có ký tự điều khiển → ngược lại 400. Chặn Host/Origin/Content-Type như mục 7.2 (403/415). Body > 1 KB → 413.
- Ghi atomically: ghi `team.json.tmp` cùng thư mục rồi `os.replace`; ghi toàn bộ 10 khóa (đơn giản hơn ghi phần khác mặc định). `threading.Lock` quanh đọc-sửa-ghi.
- Tên kỹ thuật `rd-N-…` không đổi; hook, `agent_type`, STATUS, quy trình không bị ảnh hưởng. Tên chỉ để hiển thị, **không** đưa vào `inbox.jsonl` (tin chat vẫn ghi `role` là số).
- `.gitignore` thêm `team.json`, `team.json.tmp`.

### 7.3 CLI
`python server.py [--port 4777] [--no-open] [--log PATH] [--root PATH]... [--stale-min 30]`
- Bind `127.0.0.1`. Cổng bận thì in "Cổng 4777 đang bận – có thể RD Office đã chạy (mở http://127.0.0.1:4777) hoặc dùng --port" và thoát mã 2.
- Mặc định mở trình duyệt sau 0,6 s. `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` vì console Windows dùng cp1252.

### 7.5 `board` trong `/api/state` (CR-13)
- `GET /api/state` **không** có `feature` = chế độ "Tất cả feature đang chạy" (mặc định của giao diện từ CR-13). Khi đó các khối theo-1-feature của mục 7.1 (`status`, `rooms`, `gates`, `gate_box`, `folder`) là `null`.
- `GET /api/state?feature=f` giữ nguyên v1, để golden G01–G09 không đổi.
- Cả hai chế độ đều có thêm khối `board`. Khi lọc 1 feature, `board.features` chỉ chứa feature đó.

```json
"board": {
 "mode": "all",
 "features": [
  {"feature": "agent-l", "sym": "●", "root": "D:\\Vinh\\agent-l", "branch": "feature/agent-l",
   "current": "3 – Dev (vòng 2)", "state": "running", "need_role": 3,
   "folder": {"at": "desk-3", "waiting": false, "since": null},
   "running_runs": ["a1#2"], "gate": null},
  {"feature": "bank-ocr", "sym": "▲", "root": "…", "branch": "feature/bank-ocr",
   "current": "3 – Dev (chờ Minh)", "state": "queued", "need_role": 3,
   "folder": {"at": "desk-3", "waiting": true, "since": 1796000050.0},
   "running_runs": [], "gate": null}
 ],
 "people": [
  {"role": 3, "agent_type": "rd-3-dev", "status": "running",
   "doing": {"feature": "agent-l", "run_id": "a1#2", "tool": {"name": "Edit", "text": "Sửa reconcile.py", "since": 1796000090.0}, "since": 1796000000.0},
   "queue": [{"feature": "bank-ocr", "since": 1796000050.0, "from_role": 2}],
   "last_done": {"feature": "agent-l", "end": 1795999000.0, "verdict": null},
   "runs": [ "…RUN như mục 7.1, thêm trường \"feature\" và \"sym\"; tối đa 10 lượt mới nhất…" ]}
 ],
 "gates": [{"feature": "agent-l", "sym": "●", "index": 2, "label": "Duyệt thiết kế",
            "files": [{"name": "02_spec.md", "url": "/api/doc?feature=agent-l&path=02_spec.md"}],
            "summary": "…", "summary_ts": 0, "pending_approve_id": null}],
 "timeline": [{"run_id": "a1#2", "role": 3, "feature": "agent-l", "sym": "●", "round": 2,
               "start": 0, "end": null, "status": "running", "verdict": null}],
 "warnings": [{"code": "role_double_booked", "roles": [3], "features": ["agent-l", "bank-ocr"], "text": "…"}],
 "attention": ["gate"]
}
```
- `people` luôn đủ 8 phần tử. Thêm phần tử `role: 0` cho Claude, với `status` = trạng thái lead (mục 6.1).
- `gates` liệt kê mọi chốt đang chờ của mọi feature. `attention` gộp từ mọi feature.
- `timeline` gồm các lượt trong 24 giờ gần nhất, tối đa 300 lượt.
- `chat.messages` trả cả tin theo vai (`role` khác null). Client lọc theo luồng: luồng Claude lấy `role == null`, luồng người N lấy `role == "rd-N-…"`.

## 8. Chat, Monitor và skill (BR-19..23, CR-07)
### 8.1 `watch_inbox.py`
| Lệnh | Hành vi |
|---|---|
| `--stream` (mặc định) | Đọc `.inbox_cursor.json` (`{"offset","ino","heartbeat"}`), dùng `IncrementalJsonlReader` từ offset, poll 1 s. Mỗi tin mới in **đúng 1 dòng** rồi flush, sau đó ghi cursor (ghi file tạm rồi `os.replace`). Mỗi 5 s cập nhật `heartbeat`. Không có cursor thì bắt đầu từ 0 (inbox nhỏ). Có cursor thì khởi động lại không phát lại tin cũ (R-05). Không bao giờ thoát vì lỗi dữ liệu; Ctrl+C thì thoát 0. |
| `--once` | Như stream nhưng in tin chưa giao rồi thoát |
| `--all` | In mọi tin, không đổi cursor |
| `--ack ID [ID…]` | In `ACK <id>` + nội dung đầy đủ của tin (nhiều dòng), thoát 0. **Không ghi file**: hook ghi PreToolUse Bash có id, đó là tín hiệu "đã nhận" |
| `--inbox PATH` | Mặc định `inbox.jsonl` cạnh script |

Định dạng dòng in (xuống dòng trong text thay bằng ` ⏎ `, text cắt 1500 ký tự):
```
[RD-INBOX] m261129221005-a3f9 | approve | feature=rd-office-dashboard | gate=2 Duyệt thiết kế | role=- | text="Duyệt. Lưu ý…" | ack: python D:/Vinh/ai-agent/watch_inbox.py --ack m261129221005-a3f9
```
`new_request` thêm `title="…" | suggest=<kebab> | attach=a;b`.

### 8.2 Lệnh Monitor của Team Lead
Monitor (chạy bền, mỗi dòng stdout là 1 thông báo):
```
"C:/Python314/python.exe" -u "D:/Vinh/ai-agent/watch_inbox.py" --stream
```
Quy ước xử lý mỗi thông báo `[RD-INBOX] <id>`:
1. Khi bắt đầu xử lý (Team Lead đang rảnh), chạy Bash `"C:/Python314/python.exe" "D:/Vinh/ai-agent/watch_inbox.py" --ack <id>`. Giao diện chuyển tin sang "đã được nhận". Lệnh phải ngắn (hook cắt `command` ở 200 ký tự).
2. Xử lý theo kind (8.3). Kết thúc lượt trả lời là sự kiện Stop, giao diện chuyển sang "đã trả lời" và hiện nội dung.

### 8.3 Skill `~/.claude/skills/rd-office/SKILL.md` (CR-07, Dev viết)
Khi PM gõ `/rd-office`, Team Lead làm các bước sau:
1. `curl -s http://127.0.0.1:4777/api/health`. Nếu không có `"app":"rd-office"` thì chạy nền (`run_in_background`) `"C:/Python314/python.exe" "D:/Vinh/ai-agent/server.py"` (server tự mở trình duyệt). Nếu đã chạy thì chỉ báo URL.
2. Bật Monitor theo 8.2 (nếu trong phiên chưa có Monitor đó).
3. Quy tắc theo kind (luôn `--ack` trước; luôn theo rd-pipeline, mỗi lúc 1 vai; nếu đang có vai chạy thì trả lời "đang bận ở bước X, sẽ làm sau" và xếp hàng):

| kind | Team Lead làm |
|---|---|
| `chat` | Trả lời như tin PM trong terminal |
| `new_request` | Tạo `docs/rd/<feature_suggest hoặc tên tự đặt>/STATUS.md`, gọi bước 1 `rd-1-brse-ba` với title/text/attachments |
| `approve` | So `feature` + `gate` với STATUS. Khớp chốt đang chờ thì đánh ✅ vào STATUS và gọi vai tiếp theo. Không khớp thì trả lời lý do, không làm gì |
| `feedback` | Ghi góp ý; nếu đang ở chốt thì gọi lại vai vừa xong với góp ý (vòng sửa, tính vào giới hạn 3) |
| `redo` | Gọi lại vai `role` với lý do (vòng sửa, giới hạn 3) |
| `stop` | Dừng agent đang chạy của vai đó (TaskStop nếu có) và không gọi vai tiếp; cập nhật STATUS ghi chú "PM dừng" |

Skill ghi rõ: tin trong inbox chỉ đến từ trang localhost do chính PM thao tác trên máy này (server chặn Host/Origin lạ), nên Team Lead xử lý như thao tác của PM. Chat chỉ hoạt động khi terminal đang mở và Team Lead đang rảnh (BR-21).

## 9. Giao diện 3D (BR-18, CR-01..06, CR-08..13)
> Giao diện 2D (SVG) của v1 bị **thay** bởi cảnh 3D (CR-09). Mock 2D trong `mock/` chỉ còn làm tham chiếu **nội dung** (panel, khung duyệt, chat, dòng thời gian). Chuẩn **hình ảnh** là mock 3D: `mock3d/` (mã nguồn Vite chạy được, dữ liệu giả) và ảnh `mock3d/mock3d_*.png`.

![tổng quan](mock3d/mock3d_overview.png)

### 9.0 CR-14 – dùng gần nguyên cảnh team-office (ƯU TIÊN HƠN 9.1–9.3, 9.8, 9.10 khi khác nhau)
PM chốt: cảnh 3D phải "giống team-office". `mock3d/` nay là **bản chép `D:\Vinh\team-office\src`** chỉ đổi phần cần thiết. Mã đó là điểm xuất phát cho `web/`.

**Giữ nguyên (chép):**
- `scene/*`: Office, Building, Furniture, Outdoors + Traffic, Lighting, sky, materials, textures, Merge, Block, CameraRig, People, RoomLabels, dynamic.
- `sim/layout.ts`, `sim/types.ts`, `sim/time.ts`, `store.ts`, `ui/StageOverlay.tsx`, `ui/stages.ts`, `styles.css`.
- Tòa nhà, tường kính, cửa sổ, 4 cụm bàn, khu thư giãn (sofa, bóng bàn, ghế lười), pantry, phòng server, WC, sảnh, ngoài trời (cỏ, cây, bãi xe, đường, cổng, xe chạy).
- Bloom/tone mapping/vignette, chip phòng, thanh nút khu, nút zoom/xoay bên phải.

**Bỏ:**
- Mô phỏng lịch ngày: `sim/world.ts`, `workflow.ts`, `schedule.ts`, `nav.ts`, `rng.ts`, `config/schedule.ts`.
- `ui/TimeBar` ("Chạy tiếp"), `ui/Timeline` cũ, `ui/panels/*`, `ui/where.ts`, `ui/describe.tsx`, `TopBar`/`StatCards` cũ.
- Google Fonts; font dùng `"Segoe UI"`, mono `Consolas`.

**Đổi:**

| Thứ | Thay đổi |
|---|---|
| `data/mockSource.ts` | Thay `World` mô phỏng bằng `RdWorld`. Lớp này giữ đúng giao diện mà `scene/*` đọc: `t`, `team`, `people[]` (`pos`, `heading`, `place`, `path`, `act`, `bikeOn`), `isPresent()`, `wf.stageOf()`, `stats()`. Thêm `pose`, `status`, `carry`, `bubble`. Bản thật: `RdWorld.apply(board)` mỗi lần poll + `director.ts` (mục 9.4) đặt `pos`/`path`. `t` = giờ thật (bầu trời ngày/đêm theo giờ), hoặc theo nút giao diện |
| `sim/layout.ts` ROOMS | `dev` → "Phòng làm việc chung", `meeting` → "Phòng PM", `lounge` giữ "Khu thư giãn". Các phòng khác giữ làm cảnh |
| Chỗ ngồi 8 vai (`RD_SEATS`, x/z mét) | Dùng ghế dãy sau của 4 cụm bàn sẵn có, theo chữ U. 1 Linh (3.1, 1.1) · 2 Khánh (5.7, 1.1) · 3 Minh (11.9, 1.1) · 4 Hải (14.5, 1.1) · 5 Phương (14.5, 6.5) · 6 Thảo (11.9, 6.5) · 7 An (5.7, 6.5) · 8 Quân (3.1, 6.5). Mọi ghế nhìn +z. 32 bàn còn lại để trống làm cảnh |
| Bàn Claude | Bàn riêng gỗ sồi + 2 màn hình ở lối giữa 4 cụm: mặt bàn tâm (8.85, 5.1), ghế (8.85, 4.35). Bảng tên "★ Claude · Team Lead" |
| Chỗ rảnh (`IDLE_SPOTS`) | 3 chỗ sofa (1.6 / 2.8 / 4.0, z 13.95), 3 ghế lười (6.4, 17.75), (7.9, 17.95), (9.1, 17.45), 2 người đánh bóng bàn (5.55, 15.76) và (9.2, 15.76) |
| Phòng PM | Phòng họp cũ (bàn họp, TV, ghế giữ nguyên). Hồ sơ chờ duyệt đặt trên bàn họp (`MEET_TABLE.x0 + 1.4 + slot·1.8`, z0 + 0.45). Đèn điểm vàng nhấp nháy và chip "Chờ bạn duyệt · ● f1 · ▲ f2" lơ lửng trên phòng |
| `People.tsx` | Tư thế lấy từ `pose` (type/sit/stand/walk/beanbag). Khi `carry`: hai tay đưa trước, cầm bìa kraft + nhãn feature. Bong bóng tool: người ngồi thì bong bóng chĩa sang trái, người đi/đứng thì sang phải, để 2 bong bóng gần nhau không đè. Nhãn tên chỉ hiện khi rê chuột, chọn, hoặc có bong bóng. Bỏ chấm "!" và "z z" |
| `RdLayer.tsx` (mới, trong Canvas) | Bảng tên bàn. Góc nhìn xa (Toàn cảnh, Tòa nhà) chỉ hiện ô số "3" (+ FAIL) để không đè nhau; góc gần (Phòng chung, Phòng PM) hiện "3 · Minh · Dev" + L2/bỏ qua. Ngoài ra: dấu XONG, vũng sáng đèn bàn, khăn "bỏ qua", hồ sơ đa feature, chip phòng PM, 2 đèn bàn cố định + 1 đèn phòng PM |
| Dấu "XONG" | Sprite nền ngà, viền đỏ son. Góc xa: y = 3.3 m, cỡ 2.1 m (đọc được ở Toàn cảnh, nằm trên các chip). Góc gần: y = 2.35 m, cỡ 0.95 m |
| `RoomLabels.tsx` | Bỏ chip "Team Dev · 10/10 có mặt". Chip "Phòng làm việc chung" đặt ở (8.8, z mép trước) |
| Nút khu (`StageOverlay`) | Toàn cảnh / Tòa nhà / Phòng chung (`team`: target (9.0, 0.5, 4.4), dist 21) / Phòng PM (`meeting`) / Khu thư giãn (`lounge`). Bỏ DetailCard (thông tin chuyển sang Thẻ người ở panel phải) |
| Lớp UI | Phong cách team-office: topbar có logo, ô "Feature: Tất cả đang chạy (n)", nút "+ Yêu cầu mới", đồng hồ, nút giao diện. **6 thẻ số liệu**: Đang làm / Chờ duyệt / Chờ người bận / Xong hôm nay / Token hôm nay / Cảnh báo. Dải trạng thái theo feature (chốt chờ thì nền mực + "Mở khung duyệt"). Sân khấu 600 px + panel phải 450 px (Thẻ người: Trạng thái/Chat; Nhật ký; Chat với Claude). Dòng thời gian 8 làn bên dưới. Khung duyệt mép trên 470 px. Nội dung như mục 9.5–9.7 |
| Màu | Giữ bảng `--accent` xanh ngọc + `--s-*` của team-office. **Đỏ son `--shu` #C8352B (đêm #E0483B) chỉ cho dấu XONG và nút Duyệt**. Lý do không xung đột: team-office dùng đỏ `--s-blocked` cho "bị chặn", mà Phòng R&D không có trạng thái này (chờ quyền dùng vàng `--s-qa`, stale dùng đèn mờ), nên đỏ trên màn hình chỉ còn mang nghĩa "đóng dấu" |

Ảnh chuẩn (chụp từ `mock3d/` bằng `scripts/shoot.mjs`, `fullPage`): `mock3d/mock3d_overview.png`, `mock3d_walk.png`, `mock3d_gate.png`, `mock3d_night.png`, `mock3d_chat.png`.

**Hiệu năng (CR-14 hạ ngưỡng):** mục tiêu **≥ 35 fps** ở cửa sổ 1600×1000 trên máy này, bằng team-office. Đo trên mock (Chrome GPU, ANGLE D3D11):

| Cảnh | fps |
|---|---|
| Toàn cảnh | 48–51 |
| Đêm | 39–49 |
| Phòng PM + khung duyệt | 44–47 |
| Phòng chung (walk) | 57–59 |
| Camera bay liên tục qua 5 khu | 32–38 |

Khoảng 580 draw call. Đã tối ưu rẻ so với team-office:
- Bloom `multisampling` 4 → 0.
- `dpr` [1, 2] → [1, 1.5].
- Shadow map 2048 → 1024.

Nếu máy yếu hơn thì làm thêm (không bắt buộc): tắt Vignette, gộp xe chạy, giảm cây.


### 9.1 Bố cục trang (1600×1000)
```
┌ Header 56px: [R&D] Phòng R&D · Feature [Tất cả đang chạy (2) ▾] · Phiên [Tất cả ▾] · [+ Yêu cầu mới] · ☾/☀ · ● Cập nhật hh:mm:ss ┐
├ Dải 34px: mỗi feature đang chạy 1 cụm "● agent-l: 3 – Dev vòng 2 (Minh đang làm)" · "n/2 feature song song"            ┤
│   hoặc banner nền mực: "◆ 2 chốt chờ bạn duyệt: ● agent-l – Duyệt thiết kế · ▲ bank-ocr – Duyệt requirement [Mở khung duyệt]" │
├──────── Sân khấu 3D (canvas, ~1085×700) ─────────────┬──── Panel phải 470px ─────────────────┤
│ [gợi ý thao tác]                                      │ [Thẻ người] [Nhật ký] [Chat với Claude] │
│ [Toàn cảnh] [Phòng chung] [Phòng PM]  (góc dưới trái) │                                        │
├──────── Dòng thời gian 8 làn theo người (~170px) ────┴────────────────────────────────────────┤
```
Màn hình < 1100 px: panel phải xuống dưới sân khấu. Lớp HTML phủ (header, panel, khung duyệt, dòng thời gian) là React DOM, **không** vẽ trong canvas.

### 9.2 Mặt bằng tầng (mét; x → phải, z → về phía camera; tầng 30 × 20) – CR-12
| Khu / vật | Toạ độ | Ghi chú |
|---|---|---|
| Phòng PM (kính) | x 22.5..30, z 0..7.5; cửa ở tường kính trước x 23.4..24.6 | Thảm xanh than; bàn duyệt x 24.6..27.6, z 2.6..3.4; ghế trống (PM là người dùng); bảng trắng; chỗ đặt hồ sơ cạnh bàn `PM_VISIT (26.1, 4.1)` |
| Phòng làm việc chung | toàn bộ phần còn lại | Sàn gỗ; tường sau và trái cao 3 m có cửa sổ; tường phải và trước là gờ thấp 0.5 m để nhìn vào |
| Bàn Claude (Team Lead) | mặt bàn x 11.8..14.2, z 9.4..10.1; ghế (13, 8.9); chỗ đứng nộp hồ sơ (13, 10.85) | Ở giữa, 2 màn hình, thảm riêng |
| 8 bàn vai (chữ U theo quy trình) | dãy sau, ghế z = 2.0: 1 Linh x 2.4 · 2 Khánh x 6.6 · 3 Minh x 10.8 · 4 Hải x 15.0 · 5 Phương x 19.2. Dãy trước, ghế z = 16.4: 6 Thảo x 26.4 · 7 An x 21.6 · 8 Quân x 16.8 | Mặt bàn 1.5 × 0.7 ngay trước ghế (z + 0.45..1.15). Người ngồi quay về camera. Có đèn bàn, màn hình, bảng tên |
| Góc sofa | 2 sofa x 0.5..4.1 tại z 14.25 (nhìn +z) và z 18.75 (nhìn −z); bàn trà giữa | 8 chỗ ngồi `SOFA_SEATS` |
| Làn đi | làn sau z = 6.5 (x ≤ 22), làn trước z = 13; băng ngang giữa 2 làn ở x ∈ {6.2, 17.6, 21.2} (tránh bàn Claude) | Lối vào bàn: đi dọc `aisleX = x_ghế + 1.25` |

Đường đi `route(from, to)` (đã có trong `mock3d/src/layout.ts`, Dev dùng lại):
- Điểm: `{desk:n}`, `{sofa:i}`, `'lead'` (đứng trước bàn Claude), `'leadSeat'`, `'pm'`.
- Thuật toán: đi từ chỗ ra lối riêng tới làn của mình. Nếu khác làn thì đi tới cột băng ngang gần nhất, sang làn kia. Đi dọc làn tới lối của đích rồi vào chỗ. Đây là đường gấp khúc trục x/z, không cần A*.
- Tốc độ đi 2.2 m/s. Quay người bằng damp theo hướng đoạn. Bước chân và lắc tay theo `sin(t·9)`, như team-office.

Camera (`CameraControls`, fov 30), 3 góc nhìn:
| Góc nhìn | target | dist | az | polar |
|---|---|---|---|---|
| Toàn cảnh | (14.6, 0, 10.2) | 44 | 0.30 | 0.86 |
| Phòng chung | (12.5, 0, 8.2) | 24 | 0.22 | 0.82 |
| Phòng PM | (24.5, 0.4, 7.6) | 15 | 0.30 | 0.82 |

Mở khung duyệt thì camera bay tới "Phòng PM" để phòng PM nằm phía trên khung, như `mock3d_gate.png`.

### 9.3 Nhân vật, bàn, hồ sơ – trạng thái ↔ hình (phải đúng dữ liệu thật)
- **Nhân vật**: rig low-poly của team-office (`People.tsx`: chân, thân bo góc, tay, đầu tròn, tóc). Mỗi vai một màu áo cố định (bảng `TEAM` trong mock). Trên đầu có chip tròn chữ cái đầu của tên (`team.json`). Claude có thêm nhãn "Claude · Team Lead".
- **Trạng thái người** (`board.people[].status`, mục 7.5), xét theo ưu tiên:

| status | Vị trí / tư thế | Bàn | Nhãn |
|---|---|---|---|
| `waiting_perm` | ngồi bàn, không gõ | đèn bàn bật | biển nhỏ nền đèn vàng trên bàn: "Chờ bạn cho phép trong terminal" |
| `running` | ngồi bàn, gõ phím | **đèn bàn bật** (đèn điểm + vũng sáng ấm trên sàn), màn hình sáng | bong bóng tool: "<feature> · <câu mô tả tool> · mm:ss" |
| `stale` | ngồi bàn, gục nhẹ | đèn bàn **mờ 30%** | "có thể đã dừng · X phút" |
| `done` | về sofa | **dấu tròn đỏ son "XONG"** lơ lửng trên bàn (sprite 1.5 m, nhấp nhô nhẹ). Chỉ dấu này và nút Duyệt dùng đỏ son | bảng tên kèm `FAIL`/`PASS` nếu có verdict |
| `skipped` | về sofa | phủ khăn gạch chéo lên mặt bàn | bảng tên kèm "bỏ qua" |
| `idle` | sofa | tắt | — |

- `done` chỉ hiện khi người đó đang rảnh và lượt gần nhất (trong phạm vi lọc feature) đã xong. Khi người đó nhận việc mới thì dấu biến mất.
- **Hồ sơ** (CR-13): bìa kraft 0.34 × 0.25 m. Nhãn HTML nổi `ký-hiệu tên-feature`, ví dụ "● agent-l".
  - Ký hiệu cấp theo thứ tự feature xuất hiện: ● ▲ ■ ◆. **Không thêm màu.**
  - Vị trí lấy từ `board.features[].folder.at`:
    - `desk-n`: hồ sơ đang làm nằm giữa bàn; hồ sơ chờ nằm ở góc phải bàn, xếp chồng mỗi chiếc cao 6 cm, nhãn thêm chip "chờ", bìa nét đứt.
    - `pm`: trên bàn PM, xếp ngang.
    - `lead`: trên bàn Claude.
    - `carried`: chỉ có trong hoạt ảnh, người cầm trước ngực, hai tay đưa ra trước.
- **Phòng PM**: khi có chốt chờ, đèn điểm trong phòng nhấp nháy nhẹ (cường độ 0.75..1, chu kỳ 3 s) và nhãn "Phòng PM · n chốt chờ duyệt" nền đèn vàng.
- **Bảng tên trên bàn**: `số · Tên · Vai`, ví dụ "3 · Minh · Dev", kèm `L2` khi lượt ≥ 2 đang chạy. Bàn đang làm có viền đèn vàng.

### 9.4 Sự kiện → hoạt ảnh (đạo diễn hoạt ảnh `src/anim/director.ts`)
Hoạt ảnh suy ra từ **khác biệt giữa 2 lần poll** (`prev.board` → `next.board`). Lần tải đầu tiên không chạy hoạt ảnh: mọi thứ đặt thẳng vào vị trí cuối.

| Thay đổi phát hiện | Hoạt ảnh (theo thứ tự) |
|---|---|
| người n: `idle/done/skipped` → `running` (feature F) | 1) Nếu hồ sơ F đang ở `lead` hoặc `pm`: Claude đứng dậy, cầm hồ sơ F, đi tới bàn n, đặt hồ sơ, về ghế. 2) Song song: n đứng dậy khỏi sofa, đi tới bàn n, ngồi. Đèn bàn bật (fade 0.4 s). Bong bóng tool hiện |
| người n: `running` → `done` (lượt của F xong) | Dấu XONG "đóng" 1 lần (scale 1.6 → 1, 0.38 s). Đèn tắt. n cầm hồ sơ F đi tới **đích mới của hồ sơ F**: `desk-m` (người kế tiếp đang làm hoặc hồ sơ phải chờ ở đó), `pm` (chốt duyệt), `lead` (còn lại). Đặt hồ sơ rồi về sofa |
| verdict FAIL ở vai 5 hoặc 6 | Như dòng trên; đích tự nhiên là `desk-3` (STATUS chuyển về Dev). Bong bóng ngắn "FAIL → mang về bàn Minh" |
| hồ sơ F: `pm` → khác (chốt được duyệt, STATUS ✅) | Claude đi vào phòng PM, cầm hồ sơ, mang tới đích mới |
| người n: → `waiting_perm` / `stale` | Không đi lại; đổi biển hoặc đèn tại chỗ |
| tool hiện tại đổi | Thay chữ bong bóng (không hoạt ảnh) |
| hồ sơ đổi chỗ mà không khớp dòng nào ở trên | Claude mang hồ sơ từ chỗ cũ tới chỗ mới |

Quy tắc chạy hoạt ảnh:
- Mỗi nhân vật có **hàng đợi việc** riêng. Việc tiếp theo chỉ bắt đầu khi việc trước xong, để không giật.
- Mỗi việc tối đa 8 s. Nếu đường dài hơn thì tăng tốc cho vừa.
- Hàng đợi một người dồn quá 3 việc (poll chậm hoặc tab bị ẩn lâu) thì bỏ qua các việc trung gian và đặt thẳng trạng thái cuối.
- Vị trí đích luôn tính lại từ state mới nhất, nên hoạt ảnh chỉ là đường chuyển tiếp, không bao giờ làm sai trạng thái cuối.
- `prefers-reduced-motion: reduce`: không đi bộ, không nhấp nháy, không đóng dấu; nhân vật và hồ sơ dịch chuyển tức thời.
- Tab ẩn: dừng vòng render (`frameloop="never"`) và poll 10 s. Khi hiện lại thì đặt thẳng trạng thái cuối.

### 9.5 Tương tác
- Bấm nhân vật hoặc bàn n → panel phải mở **Thẻ người** của vai n (CR-12). Bấm bàn hoặc nhân vật Claude → Thẻ người của Team Lead. Bấm phòng PM → khung duyệt nếu có chốt đang chờ, ngược lại là lịch sử chốt (bảng `gates` của từng feature).
- Rê chuột lên người hoặc bàn: chip mở rộng tên + vai, con trỏ thành bàn tay. Kéo để xoay, cuộn để phóng to, chuột phải để di chuyển. 3 nút góc nhìn ở góc dưới trái.
- **Thẻ người** có 2 tab con:
  - **Trạng thái**: nội dung CR-03 giữ nguyên.
    - Đầu thẻ: avatar, `Tên · Vai ✎` (đổi tên, CR-08), `rd-N-…`, chip trạng thái.
    - Dòng "Đang làm: ● feature · bước" và danh sách "Hồ sơ đang chờ: ▲ feature · bước · chờ từ hh:mm (ai nộp)" (CR-13).
    - Danh sách lượt (mọi feature, mỗi lượt gắn ký hiệu + tên feature): việc được giao, giờ, thời lượng, tool đang chạy, `tool_counts`, `files`, token mới/cache, model.
    - File kết quả mở bằng viewer. Nút "Làm lại vai này…" (bắt buộc lý do) và "Dừng" (xác nhận 1 bước); gửi `redo`/`stop` kèm `feature` của lượt đang chọn.
  - **Chat với <Tên>** (CR-12): luồng riêng = tin inbox `kind=chat` có `role = rd-N-…`.
    - Dòng nhỏ cố định: "Tin đi qua Claude (Team Lead) · Claude chuyển cho <Tên> hoặc trả lời thay khi <Tên> đã xong".
    - Trả lời và trạng thái tin suy ra như mục 6.6 (ack + Stop). Nhãn người trả lời là "<Tên> (qua Claude)".
- Tab **Chat với Claude** (panel phải): tin `role = null`, như v1.
- Tab **Nhật ký**: như v1, lọc theo feature đang lọc; mỗi mục có ký hiệu feature.

### 9.6 Khung duyệt, viewer, yêu cầu mới, tiêu đề tab
Nội dung giữ như v1 (BR-22, CR-01, CR-02, CR-06, Q-11). Thay đổi:
- **Nhiều chốt cùng chờ** (CR-13): banner liệt kê từng chốt. Khung duyệt có thanh chọn chốt (mỗi feature một tab: "● agent-l – Duyệt thiết kế", "▲ bank-ocr – Duyệt requirement"). Tin `approve`/`feedback` luôn kèm `feature` + `gate` của tab đang mở.
- Khung duyệt đặt mép trên ở ≈ 420 px (màn 1000 px cao), để sân khấu phía trên vẫn thấy phòng PM sáng đèn, hồ sơ trên bàn PM và người nộp. Lớp phủ `z-index` cao hơn mọi nhãn HTML trong cảnh (nhãn cảnh `zIndexRange ≤ 30`, khung duyệt `z-index: 1000`).
- Nút Duyệt: nền đỏ son, dấu ✓ trong vòng tròn trắng (bỏ chữ 承認 theo CR-10).
- Tiêu đề tab: "(!) Cần duyệt – Phòng R&D" / "(!) Chờ cấp quyền – Phòng R&D", bình thường là "Phòng R&D". Favicon SVG tự vẽ: bìa hồ sơ + chấm đỏ khi cần chú ý.

### 9.7 Dòng thời gian
- 8 làn theo người, nhãn "N · Tên · Vai" ≥ 12 px, cột nhãn 150 px, bước làn 15.5 px.
- Mỗi thanh là một lượt, ghi tên feature (và `L2`, `FAIL` nếu có). Feature thứ hai trở đi phân biệt bằng **sọc chéo**, không thêm màu. Lượt đang chạy màu đèn vàng; lượt stale nét đứt; lượt xong màu `--ink-soft`.
- Lọc 1 feature thì chỉ hiện lượt của feature đó. Vạch "bây giờ" nét đứt màu mực. Vai 4 bỏ qua thì ghi "bỏ qua" trong làn.

### 9.8 Màu, chữ, ngày/đêm (CR-10)
- **Toàn bộ chữ tiếng Việt.** Không còn ký tự Nhật/Hán nào: bỏ 研究開発室, tên phòng Nhật, 承認, 済, 廊下, 受付. Tiêu đề trang là "Phòng R&D". Font duy nhất `"Segoe UI","Segoe UI Variable",system-ui,sans-serif`. **Không tải font ngoài** (team-office dùng Google Fonts → bỏ).
- Token CSS cho lớp HTML giữ như mục 9.3 cũ (giấy `--paper`, mực `--ink`, đèn `--lamp`, đỏ son `--shu` chỉ cho dấu XONG + nút Duyệt). Bỏ `--font-jp`. Bảng giá trị chuẩn nằm trong `mock3d/src/styles.css`.
- Cảnh 3D: sàn gỗ `planks('#D7BB93')`, tường trắng `#ECEEF1`, kính `#B9DCEB` (opacity 0.14), phòng PM thảm `#5E6A80`, sofa `#3E8C83`; nền canvas ngày `#E9E4DA`.
- **Đêm** = văn phòng ban đêm:
  - Nền `#0E1219`. Hemisphere `#5A6E96`/`#20242E` cường độ 1.15. Ánh trăng định hướng `#9BB4FF` 0.7. Cửa sổ tối `#2B3A55`.
  - Bàn đang làm sáng rõ: đèn bàn emissive ×1.5, vũng sáng opacity 0.95.
  - Dấu XONG đỏ son `#E0483B`, không tone-map.
- Ngày/đêm theo `prefers-color-scheme`, nút chuyển Tự động → Ngày → Đêm, lưu `localStorage`.
- Quy tắc câu chữ trung tính (xưng "bạn") giữ như CR-08 (mục 9.9).

### 9.9 Tên hiển thị & quy tắc câu chữ (CR-08, giữ nguyên)
- Tên người lấy từ `team` (mặc định Linh, Khánh, Minh, Hải, Phương, Thảo, An, Quân, Claude, PM), cắt "…" ở 14 ký tự, tên đầy đủ trong tooltip. Đổi tên bằng ✎ trong Thẻ người → `PUT /api/team`.
- Xưng hô "bạn", không giả định giới tính. Chip trạng thái tin nằm trọn trong khung chat; danh sách tin `min-height:0; overflow:auto`; composer `flex:none`.

### 9.10 Hiệu năng (mục tiêu ≥ 50 fps ở 1600×1000 trên máy này)
Đo trên mock 3D (Chrome, GPU thật qua ANGLE D3D11, `mock3d/scripts/shoot.mjs`): **60 fps** (chạm trần vsync) ở cả 5 cảnh lẫn lúc camera bay liên tục; khoảng 300 draw call, khoảng 31k tam giác. Để giữ mức này, Dev phải tuân thủ:
1. ~~Không dựng cảnh ngoài trời, không postprocessing~~ — **CR-14 bỏ quy tắc này**: giữ ngoài trời và Bloom của team-office. Ngưỡng mới ≥ 35 fps (mục 9.0).
2. Toàn bộ vật tĩnh (sàn, tường, nội thất) nằm trong `<Merge>` của team-office: gộp theo vật liệu, không di chuyển sau khi mount.
3. **Số đèn cố định**: 1 hemisphere, 1 directional có bóng (shadow map 1024, PCFSoft), 2 point light cho bàn đang làm (gán lại vị trí, không tạo mới), 1 point light phòng PM. Không thêm/bớt đèn lúc chạy, để tránh biên dịch lại shader.
4. Vật liệu dùng chung qua `mat()` cache. Mỗi nhân vật chỉ 4 vật liệu.
5. Nhãn HTML (drei `Html`) ≤ 40 cái. Dấu XONG dùng sprite canvas, không dùng HTML.
6. `dpr={[1, 1.5]}`, `antialias: true`. Tab ẩn thì `frameloop="never"`.
7. Ngân sách (CR-14): ≤ 700 draw call ở Toàn cảnh; số đèn điểm thêm cố định (2 đèn bàn + 1 đèn phòng PM) ngoài đèn sẵn có của team-office.

### 9.11 Mock 3D: cách chạy và cách chép sang `web/`
`mock3d/` là dự án Vite độc lập (`npm ci && npx vite build`, rồi phục vụ `dist/` bằng `python -m http.server 4790 --bind 127.0.0.1`). Tham số URL:
- `?scene=overview|walk|gate`
- `&theme=night`
- `&view=chat` (tab Chat với người)
- `&p=0..1` (vị trí người đang đi trong cảnh walk)

Dev **chép** `layout.ts`, `Scene.tsx` (tách thành các file ở mục 3.1), `styles.css`, `scripts/shoot.mjs` sang `web/`, rồi thay dữ liệu giả `mock.ts` bằng dữ liệu từ `/api/state`. Giữ `?mock=` cho QC chụp ảnh.

## 10. Xử lý lỗi & biên
| Tình huống | Xử lý |
|---|---|
| Chưa có events.jsonl | `warnings:no_log`, phòng idle; STATUS vẫn hiển thị |
| File bị xóa/thay khi đang chạy | mục 6.2; không văng exception |
| Dòng JSON hỏng (hoàn chỉnh) | Bỏ, `bad_lines += 1` |
| Dòng cuối ghi dở | Giữ trong `buf`, không parse, không đếm lỗi |
| Sự kiện thiếu `ts`/`hook_event_name` | Bỏ qua |
| `ts` lệch thứ tự | Sắp xếp ổn định theo ts khi build |
| SubagentStop thiếu | Run → stale sau 30 phút; handback prompt đóng run (end_source=handback) |
| Agent không phải rd | Bỏ qua |
| STATUS lệch mẫu/thiếu | Dòng không parse được thì bỏ; thiếu file thì `status_missing`, phòng chỉ theo sự kiện |
| Transcript thiếu/ngoài thư mục cho phép | `tokens=null` |
| inbox.jsonl hỏng một dòng | Bỏ dòng đó (cả server và watcher) |
| Server lỗi build | 500 JSON. UI giữ trạng thái cũ, chấm kết nối rỗng + "Mất kết nối – server đã dừng?" |
| Cổng bận | Thoát 2 kèm hướng dẫn |
| Body POST quá lớn/sai | 413/400; UI hiện lỗi ngay dưới ô nhập, không mất nội dung đã gõ |

## 11. Danh sách task (toàn bộ cho Dev; **bước 4 AI/OCR bỏ qua**)
| Task | File | Mô tả | Tiêu chí xong |
|---|---|---|---|
| T-01 | `hook.py` | CR-05/CR-04: `last_assistant_message` cắt ở **4000**; thêm `message`, `notification_type` vào KEEP (`message` cắt 600). Giữ async/nuốt lỗi/exit 0. Không đổi định dạng cũ | Chạy với stdin rỗng/JSON hỏng vẫn exit 0; dòng mới có trường mới; AC-18 |
| T-02 | `rdoffice/jsonl_reader.py`, `tests/test_reader.py` | IncrementalJsonlReader (mục 6.2) | test_reader: dòng dở, append tiếp, đổi tên `.old` + file mới, xóa file, size giảm, UTF-8 nhiều byte bị cắt giữa chừng |
| T-03 | `rdoffice/status_md.py` | discover_features, parse_status (mục 6.3, 6.4) | Parse đúng STATUS thật của repo + fixture G01/G07 |
| T-04 | `rdoffice/describe.py` | describe(), classify_prompt() | Bảng câu mô tả cho mọi tool có trong events.jsonl thật |
| T-05 | `rdoffice/state.py` | EventStore + build_state (mục 6.1, 6.3, 7.1) | G01–G06, G09 pass |
| T-06 | `rdoffice/tokens.py` | TokenReader (mục 6.5) | G08 pass; chạy được trên transcript thật |
| T-07 | `rdoffice/inbox.py` | validate/append/read/message_status/gate_box pending (mục 6.6) | G07 pass; 6 kind đều có test validate hợp lệ + không hợp lệ |
| T-08 | `server.py` | CLI, route, bảo mật Host/Origin/path, cache 1 s (mục 7) | AC-01, AC-05, AC-07, AC-12, AC-13 |
| T-09 | `watch_inbox.py` | stream/once/all/ack, cursor + heartbeat (mục 8.1) | AC-09; khởi động lại không phát lại tin cũ |
| T-10 | `web/` khung dự án, `web/index.html`, `src/main.tsx`, `src/styles.css` + `src/rd.css`, `src/api/*` | CR-09/14: chép cấu hình Vite + `styles.css` từ team-office (`npm ci` với lockfile chép), bỏ Google Fonts (Segoe UI/Consolas); thêm `rd.css` (mock3d); poll + kiểu dữ liệu; ngày/đêm theo giờ thật + nút; responsive; reduced-motion | `npm run build` sạch lỗi TS; AC-06, AC-25 |
| T-11 | `web/src/scene/*` (chép từ `mock3d/src/scene`), `web/src/data/rdWorld.ts`, `web/src/rd/RdLayer.tsx`, `web/src/anim/director.ts` (+ `*.test.ts`) | CR-14: cảnh team-office đã đổi như mục 9.0; `RdWorld.apply(board)` thay `mockSource` (giữ giao diện mà scene đọc); `RdLayer` (bảng tên xa/gần, XONG, đèn bàn, khăn bỏ qua, hồ sơ đa feature, phòng PM chờ duyệt); director theo bảng 9.4 tính đường đi trên mặt bằng team-office (lối giữa các cụm bàn, cửa phòng PM, khu thư giãn); 5 nút khu; bấm người/bàn/phòng PM | AC-11, AC-23, AC-24, AC-26, AC-27; vitest `director` |
| T-12 | `web/src/ui/*` | Lớp HTML: header (lọc feature, mặc định "Tất cả"), dải/biểu ngữ nhiều chốt, Thẻ người 2 tab (Trạng thái + Chat theo người, CR-12), Chat với Claude, Nhật ký, dòng thời gian có tên feature, khung duyệt nhiều chốt + xác nhận (Q-11), viewer Markdown, Yêu cầu mới, Làm lại/Dừng, ✎ đổi tên, tiêu đề tab/favicon | AC-10, AC-15, AC-16, AC-17, AC-19, AC-22, AC-29; vitest `markdown` |
| T-13 | `tests/golden/*`, `tests/test_golden.py`, `tests/golden_project.py` | Tạo fixture theo mục 12.3, runner unittest | `python -m unittest discover -s tests` xanh |
| T-14 | `~/.claude/skills/rd-office/SKILL.md`, `.gitignore` | Skill theo mục 8.3; gitignore `inbox.jsonl`, `.inbox_cursor.json`, `tools/`, `team.json` | AC-20 |
| T-16 | `rdoffice/team.py`, `team.default.json`, `server.py` (route PUT), `tests/test_team.py` (+ phần UI trong T-12) | CR-08: load/save/validate (mục 7.4), `team` trong `/api/state` | AC-21; unit test: thiếu file, file hỏng, tên 0/25 ký tự, role lạ, ghi atomic |
| T-15 | `docs/rd/rd-office-dashboard/03_dev.md` | Báo cáo Dev: cách chạy, ảnh chụp ngày/đêm, lệch spec nếu có | Có đủ |
| T-17 | `rdoffice/state.py` (`build_board`), `tests/golden/G10_multi_feature/` | CR-13: khối `board` (mục 6.7, 7.5): trạng thái feature, need_role, hồ sơ, người, hàng đợi, cảnh báo mới; `parallel_roles` chỉ trong 1 feature; tin chat theo `role` | G01–G10 pass |
| T-18 | `server.py`, `web/dist/` | Phục vụ `web/dist` làm trang chính (mục 7.2), bỏ `/static`; build `npm run build` và commit `dist` | AC-28 |
| T-19 | `web/scripts/shoot.mjs`, `web/src/mock/mockState.ts` | `?mock=overview|walk|gate&theme=night&view=chat` (dữ liệu như mock3d) để QC chụp; script in fps + draw call | AC-11, AC-23 |

Thứ tự gợi ý: T-02 → T-03/T-04 → T-05 → T-17 → T-06/T-07 → T-13 → T-08/T-09 → T-16 → T-10 → T-11 → T-12 → T-19 → T-18 → T-01 → T-14 → T-15.
Lưu ý T-01: sửa hook.py ảnh hưởng mọi phiên đang chạy. Dev chỉ sửa file và tự test bằng stdin; việc thêm hook `Notification`/`PermissionRequest` vào `~/.claude/settings.json` do **Team Lead** làm (theo CR-04), không phải Dev.

## 12. Tiêu chí nghiệm thu & golden test
### 12.1 Tiêu chí nghiệm thu (đo được)
- **AC-01**: `python server.py` lắng nghe ≤ 2 s, tự mở trình duyệt. `netstat -ano` chỉ thấy `127.0.0.1:4777`. `--port 5000 --no-open` hoạt động. Cổng bận thì thoát mã 2.
- **AC-02**: 100% golden G01–G09 và test_reader pass.
- **AC-03**: Append 1 sự kiện vào events.jsonl → giao diện đổi ≤ 3 s (đo bằng đồng hồ header).
- **AC-04**: Xoay vòng thật (`os.replace` events → .old + file mới) trong lúc server chạy: không lỗi, không trùng mục nhật ký, `events_total` tăng đúng.
- **AC-05**: Log tổng hợp 20 MB + `.old` 20 MB: `/api/state` lần đầu ≤ 3 s; các lần sau (không đổi) ≤ 300 ms; thêm 100 dòng ≤ 500 ms; RSS server ≤ 400 MB.
- **AC-06**: `web/src/`, `web/index.html`, `server.py` không chứa URL `http(s)://` tới host ngoài (grep; bỏ qua comment license trong `web/dist`). Không có `fonts.googleapis`. Tab Network khi tải trang chỉ có request tới 127.0.0.1.
- **AC-07**: Chạy server + thao tác đủ 6 kind: `git status` chỉ thay đổi ở `inbox.jsonl` và `team.json` (CR-08, cả hai gitignore). Hash các STATUS.md, events.jsonl không bị server đổi.
- **AC-08**: grep `anthropic|claude.ai|api.anthropic|urllib.request|http.client` trong `rdoffice/`, `server.py`, `web/src/` → 0 kết quả.
- **AC-09**: POST chat → dòng inbox ≤ 100 ms. Watcher in ra ≤ 2 s. Chạy `--ack <id>` → chip "đã nhận" ≤ 3 s. Stop kế tiếp → "đã trả lời" kèm nội dung ≤ 3 s.
- **AC-10**: Duyệt cần đúng 2 lần bấm. Trong khi pending, nút bị khóa. STATUS.md không đổi bởi dashboard.
- **AC-11** (CR-09, CR-14): Bộ ảnh QC phải "giống team-office" (tòa nhà, nội thất, ngoài trời, chip phòng, nút khu, nút zoom/xoay) và chụp bằng `web/scripts/shoot.mjs` ở chế độ dữ liệu thật **và** `?mock=` (ngày & đêm), gồm: người rảnh ở sofa, đang làm (đèn bàn + bong bóng tool), stale (đèn mờ), xong (dấu XONG), bỏ qua (khăn gạch chéo), chờ cấp quyền (biển trên bàn), chờ duyệt (phòng PM sáng + hồ sơ trên bàn PM), 2 feature song song + 1 hồ sơ "chờ", khoảnh khắc cầm hồ sơ đi. So với `mock3d/mock3d_*.png`: bố cục và màu giống, không chữ chồng chữ, không nhãn che khung duyệt.
- **AC-12**: `Host: evil.com` → 403. POST `Origin: http://evil.com` → 403. `/api/doc?path=../../hook.py` → 404. `/doc/f/diagrams/..%2F..%2Fhook.py` → 404.
- **AC-13**: Xóa events.jsonl khi đang chạy → banner "Chưa có log", server không chết. Tạo lại file → tiếp tục hiển thị.
- **AC-14**: Trên events.jsonl thật hiện tại: Linh (vai 1) có **2 lượt** (a8df… nối tiếp), xong. Khánh (vai 2) có lượt của rd-2-architect. Agent `agent_type:""` không xuất hiện.
- **AC-15**: Form Yêu cầu mới từ chối feature gợi ý sai mẫu và tiêu đề rỗng. Dòng inbox có đủ trường của new_request.
- **AC-16**: Viewer render `01_requirement.md` và `02_spec.md` thật: bảng, list, code, ảnh `diagrams/*.png` hiển thị. Chuỗi `<script>` trong md hiện dạng chữ.
- **AC-17**: Thẻ người tab Trạng thái hiện đủ lượt (mọi feature, có ký hiệu), file, token, "Đang làm"/"Hồ sơ đang chờ". "Làm lại" không gửi được khi thiếu lý do.
- **AC-18**: Sau T-01, sự kiện Stop có `last_assistant_message` dài tới 4000 ký tự. Notification có `notification_type`.
- **AC-19**: Có active_gate hoặc waiting_perm → tiêu đề tab có "(!)" và favicon có chấm đỏ. Hết thì trở lại bình thường.
- **AC-20**: `/rd-office` trong phiên mới: server chạy (hoặc báo đã chạy), Monitor bật. Gửi chat từ dashboard thì Team Lead nhận, ack và trả lời, dashboard hiện đủ 3 trạng thái.
- **AC-21** (CR-08): Không có `team.json` → `/api/state.team` = mặc định (rd-3 = "Minh"). `PUT /api/team {"role":"rd-3-dev","name":"  Hùng "}` → 200, `team.json` có "Hùng", giao diện đổi tên ở tiêu đề phòng, nhật ký, chat ≤ 3 s. Tên rỗng/25 ký tự/role lạ → 400; `Origin: http://evil.com` → 403; `team.json` hỏng → vẫn chạy, dùng mặc định. Không còn `team.json.tmp` sót.
- **AC-22** (CR-08 + lỗi mock): (a) DevTools: nhãn làn dòng thời gian `font-size` hiển thị ≥ 12 px và chứa tên người + vai; (b) ảnh chụp chat 1600×1000: chip "Đã gửi" nằm trọn trong khung, cách mép phải panel ≥ 6 px; (c) grep `\b(anh|chị|em)\b` trong `web/src/` không ra chuỗi xưng hô giới tính; (d) tên 30 ký tự hiển thị cắt bằng `…` ở 14 ký tự.
- **AC-23** (fps, CR-09 → **CR-14 hạ ngưỡng**): `node web/scripts/shoot.mjs` (Chrome, `--enable-gpu --use-angle=d3d11`, cửa sổ 1600×1000) báo **fps ≥ 35** ở: Toàn cảnh ngày, Toàn cảnh đêm, Phòng PM + khung duyệt, Phòng chung. Lúc camera bay liên tục ≥ 30. Draw call ≤ 700. Mock hiện đạt: Toàn cảnh 48–51, đêm 39–49, Phòng PM 44–47, Phòng chung 57–59, camera bay 32–38; khoảng 580 draw call.
- **AC-24** (hoạt ảnh đúng sự kiện): vitest `director.test.ts` cho mỗi dòng của bảng 9.4 một cặp (prev, next) → danh sách việc mong đợi, ví dụ: vai 5 `running→done` verdict FAIL, F cần vai 3 → `[{who:5, carry:F, from:desk-5, to:desk-3}, {who:5, to:sofa}]`; vai 3 `idle→running` với hồ sơ ở `lead` → `[{who:0, carry:F, from:lead, to:desk-3}, …]` song song `[{who:3, from:sofa, to:desk-3}]`. Thêm 1 bài QC: phát lại events của G01 qua server với `--replay-speed` hoặc dùng mock theo bước, quan sát hồ sơ đi 1→2→…→5→3→5→…→8 và vào phòng PM ở 3 chốt.
- **AC-25** (CR-10): regex `[\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\uFF66-\uFF9F]` cho **0** kết quả trên `web/src/**`, `web/index.html`, `server.py`, và trên `document.body.innerText` + chuỗi vẽ lên canvas (`textures.ts`) ở mọi cảnh `?mock=`. Tiêu đề tab là "Phòng R&D".
- **AC-26** (CR-13): G10 pass. Ở chế độ "Tất cả": 2 hồ sơ có nhãn "● agent-l" và "▲ bank-ocr"; hồ sơ chờ nằm ở góc bàn người bận, có chip "chờ"; Thẻ người hiện "Hồ sơ đang chờ". Lọc 1 feature thì chỉ còn hồ sơ và lượt của feature đó.
- **AC-27** (reduced-motion): giả lập `prefers-reduced-motion: reduce` → khi state đổi, nhân vật/hồ sơ ở vị trí mới ngay trong khung hình kế tiếp (`window.__rd.anim.active === 0` sau ≤ 100 ms); không có nhấp nháy đèn/biển.
- **AC-28** (chạy 1 lệnh): máy không có Node trong PATH, `python server.py` vẫn mở được giao diện 3D từ `web/dist` đã commit. Đổi tên tạm `web/dist` thì `/` trả trang hướng dẫn build, server không chết. `npm run build` trên `web/` không làm đổi nội dung `web/dist` đã commit (`git diff --stat web/dist` rỗng).
- **AC-29** (CR-12): Bấm nhân vật/bàn mở Thẻ người đúng người. Tab "Chat với <Tên>" gửi tin có `role` đúng, hiện dòng "Tin đi qua Claude (Team Lead)", trạng thái tin và trả lời hiện đúng luồng người đó (không lẫn sang luồng Claude). Bấm phòng PM: có chốt thì mở khung duyệt, không có thì mở lịch sử chốt.

### 12.2 Cách chạy golden
- `tests/test_golden.py` duyệt từng `tests/golden/<case>/`. Mỗi case có:
  - `events.jsonl` (+ `events.jsonl.old` nếu có)
  - `docs/rd/<f>/STATUS.md`
  - `inbox.jsonl`, `.inbox_cursor.json`, `transcripts/…` nếu cần
  - `case.json`: `{"now": <epoch>, "feature": <f hoặc null>, "steps": [...]}`
  - `expected.json`
- Harness:
  1. Copy case vào thư mục tạm.
  2. `os.utime` mọi STATUS.md về `T0 = 1796000000`.
  3. Tạo EventStore(log, roots=[tmp], transcript_roots=[tmp]).
  4. Gọi `build_state(feature, None, now)`, so `golden_project.project(state)` với expected theo **tập con** (chỉ so khóa có trong expected; list so theo thứ tự).
  5. `steps` (nếu có): `[{"append": "<chuỗi thêm vào events.jsonl>"} | {"rotate": "<nội dung file mới>"}, …]`, mỗi bước có `"expect"` riêng.
- `project(state)` trả:
```json
{"selected_feature": "…", "events_total": 0, "bad_lines": 0,
 "rooms": {"<role>": {"status": "…", "runs": [{"round": 1, "status": "…", "duration_s": 0, "desc": "…"}]}},
 "active_gate": null, "gates": ["done", "todo", "todo"], "folder_at": "lead",
 "warnings": [{"code": "…", "roles": []}], "lead_state": "…", "attention": [],
 "messages": [{"id": "…", "status": "…", "reply_text": "…"}], "watcher_alive": false,
 "tokens": {"<run_id>": {"new": 0, "cache_read": 0, "model": "…"}},
 "board": {"features": {"<f>": {"state": "…", "need_role": 0, "folder_at": "…", "waiting": false}},
           "people": {"<role>": {"status": "…", "doing": "<feature>|null", "queue": ["<feature>"]}},
           "warnings": [{"code": "…", "roles": []}]}}
```
`rooms` chỉ gồm phòng có `status != "idle"`; `duration_s` làm tròn số nguyên.

### 12.3 Golden case (T0 = 1796000000; `+t` = T0+t; mọi sự kiện có `session_id`, `cwd`, `transcript_path = <case>/transcripts/<session>.jsonl`)
Ký hiệu một **lượt chuẩn** `RUN(sess, tu, aid, rd-N, s, e, f)` sinh 6 dòng:
- `+s` PreToolUse Agent main `tool_use_id=tu`, `tool_input={subagent_type: rd-N…, description:"Bước N: <f>", prompt:"feature: \`<f>\` …"}`
- `+s` PostToolUse Agent main, `tool_response={agentId:aid, status:"async_launched", isAsync:true}`
- `+s` SubagentStart aid rd-N
- `+(s+10)` PreToolUse Read aid `file_path=<case>\docs\rd\<f>\STATUS.md`, `tool_use_id=tu-r`
- `+(s+11)` PostToolUse Read tương ứng
- `+e` SubagentStop aid (bỏ dòng này nếu e = "-")

| Case | Dữ liệu | Kỳ vọng chính |
|---|---|---|
| **G01_full_pipeline** (f=`demo`, s1, now=+3000) | RUN a1 rd-1 0–100; a2 rd-2 200–400; a3 rd-3 500–900; a4 rd-4 1000–1100; a5 rd-5 1200–1300; a6 rd-3 1400–1600; a7 rd-5 1700–1750; a8 rd-6 1800–1900; a9 rd-7 2000–2100; a10 rd-8 2200–2300; Stop main +2310 "Hoàn tất". STATUS: 1–8 ✅, 3 gate ✅ ("✅ user duyệt", "✅ user duyệt", "✅ user deploy"); dòng 5 ghi chú "FAIL vòng 1, PASS vòng 2"; hiện tại "Hoàn tất" | 8 room `done`; room 3 runs `[{1,done,400},{2,done,200}]`; room 5 `[{1,done,100},{2,done,50}]`, verdict `PASS`; gates `[done,done,done]`; active_gate null; folder `lead`; warnings `[]`; lead `waiting_pm`; events_total 61 |
| **G02_parallel_sessions** (features `alpha`, `beta`; now=+60) | s1: RUN b1 rd-3 alpha 0–"-". s2: RUN c1 rd-6 beta 5–"-", Read beta lúc +20. STATUS alpha: dòng 4 "bỏ qua (không có AI/OCR)" | feature=null → selected `beta` (mention mới nhất +20 > +10); với `alpha`: room 3 running, room 4 `skipped`, room 6 không có, warnings `[]`; với `beta`: room 6 running, room 3 không có. (case.json có 2 bước expect cho 2 feature) |
| **G03_parallel_roles** (f=`gamma`, s1, now=+100) | RUN r1 rd-5 0–"-"; RUN q1 rd-6 30–"-" | rooms 5, 6 running; warnings `[{code:parallel_roles, roles:[5,6]}]`; folder `room-6` |
| **G04_stale** (f=`delta`, s1, now=+1901) | RUN d1 rd-3 0–"-", thêm PreToolUse Bash d1 +100 (`description:"Chạy test"`) không có Post | room 3 `stale`, run duration 1901, current_tool Bash; warnings `[{code:stale, roles:[3]}]`; folder `room-3`; lead `idle` |
| **G05_log_robust** (f=`eps5`, now=+100; mọi dòng `session_id:s1`) | `.old`: SubagentStart e1 rd-1 +0; PostToolUse Read e1 +6; PreToolUse Read e1 +5 `file_path=<case>\docs\rd\eps5\STATUS.md` (cố ý ngược thứ tự; e2 nhận feature qua ngữ cảnh session, mục 6.3 bước 4). `events.jsonl`: SubagentStop e1 +50; dòng hỏng `{"ts": 1796000060, "hook_event_name": "PreTo` + `\n`; dòng dở **không có `\n`** `{"ts": 1796000070, "hook_event_name": "SubagentStart", "agent_id": "e2", "agent_type": "rd-2-architect", "session_id": "s1"` | bước 0: events_total 4, bad_lines 1, room 1 done 50, room 2 không có. Bước 1 append `}\n`: room 2 running (start +70), events_total 5. Bước 2 rotate với file mới chứa SubagentStop e2 +90: room 2 done 20, events_total 6, bad_lines 1 |
| **G06_resume** (f=`zeta6`, s1, now=+400) | RUN a8 rd-1 0–50; UPS main +51 prompt `<agent-message from="a8">\n[Subagent hand-back] …`; PreToolUse SendMessage main +300; SubagentStart a8 +301; SubagentStop agent `x9` `agent_type:""` +305; SubagentStop a8 +360 | room 1 runs `[{1,done,50,"Bước 1: zeta6"},{2,done,59,"Tiếp tục theo tin nhắn Team Lead"}]`; không có room nào khác; log chứa 1 mục `handback` |
| **G07_chat** (f=`chat7`, s1, now=+400) | STATUS: 1 ✅, gate1 ✅, 2 ✅, gate2 "chưa", hiện tại "⛔ chờ user duyệt thiết kế"; có file `02_spec.md`. inbox: `m261201000100-0001` chat ts +100; `m261201000200-0002` approve gate 2 ts +200; `m261201000300-0003` feedback ts +300. events: Stop main +105 "cũ"; PreToolUse Bash main +110 `command:"python watch_inbox.py --ack m261201000100-0001"`; Post +111; Stop main +130 "Trả lời 1"; PreToolUse Bash main +210 ack 0002. `.inbox_cursor.json` heartbeat +395 | messages: 0001 `replied` reply_text "Trả lời 1"; 0002 `received`; 0003 `sent`; watcher_alive true; active_gate 2; gate_box.files `[02_spec.md]`, pending_approve_id 0002; folder `pm`; attention `["gate"]`; gates `[done,todo,todo]` |
| **G08_tokens** (f=`tok8`, s1, now=+400) | `transcripts/s1/subagents/agent-t1.jsonl`: msg A (`timestamp` 2026-11-30T00:53:30Z, lặp 3 dòng, usage in 2/cc 100/cr 0/out 50, model `claude-opus-5-5`); msg B (00:53:40Z, in 2/cc 10/cr 100/out 20, opus); msg C (00:58:30Z, in 1/cc 0/cr 200/out 5, `claude-sonnet-5-5`); 1 dòng không có message.id (bỏ). events: SubagentStart t1 rd-2 +0; PreToolUse Read t1 +5 `file_path=<case>\docs\rd\tok8\STATUS.md`; SubagentStop t1 +60 (`agent_transcript_path` trỏ file trên); SubagentStart t1 +300; SubagentStop t1 +330 | tokens `t1#1 = {new:184, cache_read:100, model:opus}`, `t1#2 = {new:6, cache_read:200, model:sonnet}` |
| **G09_permission** (f=`perm9`, s1, now=+40) | RUN p1 rd-3 0–"-"; PreToolUse Bash p1 +12; PermissionRequest p1 `tool_name:Bash` +13 | room 3 `waiting_perm`; attention `["permission"]`. Bước 1 append PostToolUse Bash p1 +50 (now +60): room 3 `running`, attention `[]`. Bước 2 append Notification main `notification_type:"permission_prompt"` +70 (now +80): lead `waiting_perm`, attention `["permission"]` |
| **G10_multi_feature** (CR-13; features `alpha10`, `beta10`, `gamma10`; s1; gọi `feature=null`; now=+100) | RUN a rd-3 alpha10 0–"-". RUN b rd-2 beta10 10–50. STATUS alpha10: dòng 3 "⏳", hiện tại "3 – Dev". STATUS beta10: 1 ✅, gate1 ✅, 2 ✅, gate2 ✅, dòng 3 "chưa", hiện tại "3 – Dev (chờ Minh)". STATUS gamma10: dòng 1 "chưa", hiện tại "1 – BA" | Bước 0: board.features alpha10 `{state: running, need_role: 3, folder_at: desk-3, waiting: false}`, beta10 `{state: queued, need_role: 3, folder_at: desk-3, waiting: true}`, gamma10 `{state: ready, need_role: 1, folder_at: lead}`; people 3 `{status: running, doing: alpha10, queue: [beta10]}`, people 2 `{status: done}`; warnings `[]` (2 vai khác feature không phải parallel_roles). Bước 1: append RUN x rd-3 beta10 110–"-" (now +120) → beta10 `running`, warnings `[{role_double_booked, roles:[3]}]`. Bước 2: append RUN y rd-1 gamma10 130–"-" (now +140) → thêm `[{too_many_features}]` |

Dev tạo file đúng như bảng. Giá trị kỳ vọng nào chưa nêu thì Dev tự sinh `expected.json` từ code, rồi **đối chiếu tay** với spec trước khi commit (ghi vào 03_dev.md).

## 13. Change requests của PM (sau khi requirement đã duyệt)
| CR | Nội dung | Thiết kế | Task |
|---|---|---|---|
| CR-01 | Nút "Yêu cầu mới" → `new_request` | mục 6.6, 9.5 | T-07, T-12, T-14 |
| CR-02 | Viewer tài liệu trong khung duyệt; góp ý bắt buộc; xác nhận lần 2 | mục 7.2, 9.5 | T-08, T-12 |
| CR-03 | Chi tiết phòng, "Làm lại" (lý do), "Dừng" | mục 6.1 (`files`, `tool_counts`), 7.1 `outputs`, 9.4 | T-05, T-07, T-11, T-12 |
| CR-04 | Chờ cấp quyền | mục 6.1, 9.2 | T-01, T-05, T-11 (+ Team Lead sửa settings) |
| CR-05 | hook.py 4000 ký tự + trường mới; chat "xem thêm" | mục 9.4 | T-01, T-12 |
| CR-06 | Tiêu đề tab + favicon chấm đỏ | mục 9.5 | T-12 |
| CR-07 | Skill `/rd-office` | mục 8.3 | T-14 |
| CR-08 | Tên hiển thị là người; `team.json`/`team.default.json`; ✎ đổi tên; `PUT /api/team`; sửa BR-15 | mục 7.4, 9.7 | T-16 (phụ: T-08, T-14) |
| CR-09 | Giao diện 3D đi lại kiểu team-office; Python vẫn là backend; 1 lệnh chạy | mục 3.1, 4, 7.2, 9 | T-10, T-11, T-18, T-19 |
| CR-10 | Bỏ toàn bộ chữ Nhật; dấu "XONG"; tiêu đề "Phòng R&D"; Segoe UI | mục 9.8 | T-10, T-11, T-12 |
| CR-11 | 3 phòng (PM / Test / chung) — **ĐÃ BỊ CR-12 THAY THẾ, không làm** | — | — |
| CR-12 | 2 khu (phòng PM + phòng chung, 8 bàn có bảng tên, bàn Claude giữa, sofa); Thẻ người 2 tab; chat theo người qua Claude | mục 9.2, 9.3, 9.5 | T-11, T-12 |
| CR-13 | Nhiều feature song song (≤ 2), xếp hàng khi người bận; nhiều hồ sơ có nhãn; header mặc định "Tất cả"; cảnh báo mới | mục 6.7, 7.5, 9.3, 9.4, 9.6, 9.7 | T-17, T-11, T-12, T-13 (G10) |
| CR-14 | Dùng gần nguyên cảnh team-office (tòa nhà, nội thất, ngoài trời, ánh sáng, UI); "Khu Dev" → Phòng làm việc chung (8 bàn có bảng tên + bàn Claude), "Phòng họp" → Phòng PM, Khu thư giãn = chỗ ngồi khi rảnh; bỏ mô phỏng lịch ngày; 5 nút khu; UI phong cách team-office; ngưỡng fps ≥ 35 | mục 4, 9.0, 9.10, AC-23 | T-10, T-11, T-12 |

**Mâu thuẫn với requirement và cách chốt**:
- CR-05 mâu thuẫn mục 2 "Ngoài phạm vi: sửa hook.py" của 01. **Chọn theo CR** (PM yêu cầu sau). Giới hạn: chỉ thêm trường và tăng giới hạn cắt, giữ định dạng cũ, vẫn async/exit 0.
- CR-03 "Dừng/Làm lại" có vẻ ngược với "dashboard không tự gọi agent" (mục 2). **Không mâu thuẫn** vì dashboard chỉ ghi inbox, Team Lead mới thực hiện (BR-15 giữ nguyên ở thời điểm đó; nay được CR-08 sửa).
- CR-08 **sửa BR-15**: dashboard ghi thêm `team.json` (chỉ tên hiển thị, qua `PUT /api/team`, atomic). Vẫn không ghi STATUS.md, events.jsonl, không ảnh hưởng agent/quy trình. AC-07 cập nhật tương ứng.
- Lỗi mock Team Lead phát hiện (chip chat bị cắt, "Cần anh quyết", nhãn timeline nhỏ) ghi ở mục 9.7, Dev làm đúng theo đó.
- CR-07 tạo file ngoài repo (`~/.claude/skills/`). Chấp nhận, ghi trong 03_dev.md để DevOps biết.
- CR-09 đổi ràng buộc "1 trang HTML/CSS/JS thuần, không build" đã chốt ở bước 2 (v1). **Chọn theo CR**: có bước build (Vite) lúc phát triển. Ràng buộc gốc "chạy 1 lệnh `python server.py`, offline, không CDN" vẫn giữ nhờ commit `web/dist`.
- CR-10 bỏ hanko 「済」 và tên phòng Nhật (vốn là định hướng thẩm mỹ của Team Lead ở v1, không phải BR). Không mâu thuẫn requirement.
- CR-12 bỏ "8 phòng theo thứ tự quy trình" (requirement mục 2 và BR-18 nói "mặt bằng 8 phòng"). **Chọn theo CR**: thứ tự quy trình thể hiện bằng 8 bàn xếp chữ U. Hiệu ứng bắt buộc của BR-18 vẫn có, chỉ đổi đơn vị: "phòng sáng đèn" thành "bàn sáng đèn", "phòng đóng dấu" thành "bàn có dấu XONG".
- CR-14 thay **bố cục 3D** của CR-12 (2 khu tự dựng) bằng tòa nhà team-office. Ý chính của CR-12 vẫn giữ: chỉ phòng PM + phòng chung có vai trò; Thẻ người 2 tab; chat theo người. Các phòng khác (pantry, server, WC, sảnh, bãi xe) chỉ là cảnh, không mang trạng thái. Quy tắc hiệu năng mục 9.10 (không ngoài trời, không postprocessing, ≥ 50 fps) bị CR-14 thay bằng ≥ 35 fps.
- CR-13 sửa BR-08: "2 vai cùng đang làm" chỉ cảnh báo **trong cùng 1 feature**. Khác feature là bình thường (tối đa 2 feature). Cảnh báo mới: > 2 feature, 1 vai chạy 2 lượt cùng lúc.
- CR-12 chat theo người: dashboard **không** gửi tin trực tiếp cho subagent; mọi tin vẫn vào `inbox.jsonl` (BR-15, BR-19). Team Lead chuyển tiếp bằng SendMessage hoặc trả lời thay. Ghi rõ trên giao diện.

## 14. Quyết định & phương án đã loại
| Quyết định | Lý do | Phương án loại |
|---|---|---|
| Viết mới, chỉ chép `describe()` và khung HTTP từ prototype | Prototype đọc lại toàn file mỗi lần (BR-16), khóa theo agent_id nên sai với lượt nối tiếp (đã thấy trong dữ liệu thật), gộp token | Sửa dần prototype (nhiều lỗi cấu trúc, khó test) |
| Tách `rdoffice/` thành module thuần, server mỏng | Golden test gọi `build_state` trực tiếp, không cần HTTP | Một file server.py lớn |
| Polling 2 s bằng fetch | Đơn giản, đủ "tự cập nhật"; SSE trên ThreadingHTTPServer phải giữ kết nối, dễ treo khi tắt | SSE/WebSocket |
| **Cảnh 3D chép gần nguyên team-office** (CR-09, CR-14) | PM muốn "nhìn giống team-office", đủ nội thất; chép nguyên giúp ít rủi ro hình ảnh, chỉ thay nguồn dữ liệu (`RdWorld`) và lớp `RdLayer` | Tự dựng văn phòng 2 khu (mock trước CR-14: PM chê "trống"); SVG 2D (v1) |
| Lượt = `agent_id#k` | Dữ liệu thật có SendMessage nối tiếp cùng agent_id | Khóa theo agent_id |
| Chọn mặc định theo **feature** (không theo session) | PM nghĩ theo feature; 1 feature có thể trải nhiều phiên | Chọn theo session như prototype |
| "Đã nhận" = sự kiện hook có id tin (lệnh `--ack`) | Chỉ dựa trên file có sẵn, xác định được, không cần file ack riêng; tốn khoảng 1 lệnh Bash cho mỗi tin (thuộc xử lý chat, không thuộc hiển thị) | Coi "watcher đã in" là đã nhận (sai khi Team Lead đang bận); watcher ghi file ack (thêm file, vẫn không biết Team Lead đã đọc chưa) |
| "Đã trả lời" = Stop đầu tiên sau ack cùng session | Stop luôn kết thúc lượt trả lời; vì sau ack nên không nhầm với Stop của bước đang chạy | Stop đầu tiên sau ts tin (nhầm khi Team Lead đang bận) |
| Heartbeat trong `.inbox_cursor.json` | Cho PM biết Monitor có đang chạy không (R-04) | Đoán từ sự kiện tool Monitor (không biết khi nào nó chết) |
| **Q-10**: tin gắn feature đang chọn + session_id của lead; chat có thể bỏ chọn feature để thành chat chung; new_request luôn feature null | Team Lead biết ngữ cảnh ngay; vẫn cho chat chung | Luôn là chat chung |
| **Q-11**: Duyệt có xác nhận lần 2 | Duyệt là chốt cứng của quy trình, bấm nhầm khó hoàn tác | Không xác nhận / gõ lại tên feature (quá nặng) |
| Đỏ son chỉ cho dấu "XONG" và nút Duyệt; feature phân biệt bằng ký hiệu ● ▲ ■ ◆ và sọc, không thêm màu | Giữ một điểm nhấn duy nhất (CR-10, CR-13) | Mỗi feature một màu (rối, đụng màu trạng thái) |
| Không đổi thứ tự quy trình khi phát hiện 2 vai cùng chạy, chỉ cảnh báo | BR-08 "không che giấu" | Ẩn bớt một vai |
| Viewer Markdown tự viết, escape trước | Không CDN (BR-14), chống XSS từ nội dung md | Thư viện marked.js (cần tải ngoài) |
| Chỉ đọc transcript trong `~/.claude/projects` | Path đến từ log; tránh đọc file tùy ý | Đọc mọi path trong log |
| **Commit `web/dist`** | PM chỉ cần Python để chạy (`python server.py`); Node chỉ cần khi sửa giao diện. dist ≈ 1.3 MB (gzip ≈ 340 KB), đổi không thường xuyên | Build lúc khởi động server (buộc máy chạy có Node); không commit và để DevOps build (PM phải tự build trước khi chạy) |
| Hoạt ảnh suy từ **diff 2 lần poll** + hàng đợi từng nhân vật, đích luôn tính lại từ state mới nhất | Không cần thêm API/sự kiện; hoạt ảnh không bao giờ làm sai trạng thái cuối; poll chậm hay tab ẩn thì nhảy thẳng | Server tính sẵn "kịch bản hoạt ảnh" (nặng, khó test); phát lại từng sự kiện hook (quá nhiều, giật) |
| Hồ sơ chờ nằm ở **góc bàn người bận** | Nhìn là biết ai đang là nút thắt (CR-13) | Để ở bàn Claude (không thấy chờ ai) |
| `/api/state` thêm khối `board`, giữ nguyên khối 1-feature | G01–G09 không đổi; giao diện "Tất cả" chỉ đọc `board` | Đổi toàn bộ schema sang đa feature (phải viết lại golden) |
| Tách bảng tên xa/gần + dấu XONG to ở góc xa (CR-14) | Cụm bàn team-office dày (1.3 m/ghế); bảng tên đầy đủ đè nhau ở Toàn cảnh | Ẩn hẳn bảng tên ở góc xa (mất "8 bàn có bảng tên") |
| Mock 3D đặt trong `docs/rd/<feature>/mock3d/` (không ở `web/`) | Mock là tài liệu thiết kế; Dev chép phần dùng được sang `web/` | Viết thẳng vào `web/` (Architect không viết code sản phẩm) |

## 15. Câu hỏi còn mở
Không có câu hỏi chặn Dev. Cần PM lưu ý khi duyệt:
1. Mâu thuẫn CR-05 ↔ "không sửa hook.py" đã chốt theo CR (mục 13).
2. Quy ước `--ack` thêm 1 lệnh Bash cho mỗi tin (tốn rất ít token, chỉ khi có tin). Đây là cách duy nhất để biết "đã nhận" từ file có sẵn.
3. Thêm hook `Notification`/`PermissionRequest` vào `~/.claude/settings.json` là việc của Team Lead (cấu hình), cần PM cho phép khi tới bước đó.
4. Commit `web/dist` (khoảng 1.3 MB) vào repo. PM có đồng ý không? Nếu không, mỗi máy chạy phải có Node để build.
5. Quy tắc "tối đa 2 feature, xếp hàng khi người bận" do Team Lead cập nhật trong skill `rd-pipeline` (ngoài spec này). Dashboard chỉ hiển thị và cảnh báo.
6. Fps 60 đo trên mock (dữ liệu giả, 9 nhân vật). Fps thật phụ thuộc số nhãn HTML; ngân sách ở mục 9.10.
