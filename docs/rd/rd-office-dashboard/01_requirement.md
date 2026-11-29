# 01 – Phân tích yêu cầu: RD Office Dashboard (bản 2, sau chốt duyệt 1)

Vai: BrSE/BA | Ngày: 2026-11-29 | Nguồn khách: `customer_docs/yeu_cau_khach.md` + phản hồi PM ở chốt duyệt 1

## 1. Tóm tắt nghiệp vụ
- PM có "phòng R&D ảo" gồm 8 subagent chạy lần lượt, có 3 chốt duyệt của PM. Hiện muốn biết agent nào đang làm gì, lúc nào xong thì phải đọc hội thoại/STATUS.md thủ công.
- Lời PM: "làm màu là chính... t chỉ nhìn cái giao diện trên màn hình kiểu hình 2D, t click vô đó chat luôn là m nhận được trong này luôn... ko mất thêm token cho việc hiển thị, hoặc là polling cái status... mục đích là hiển thị thôi, để nhìn thấy các agent đang làm gì, ai làm gì".
- Mục tiêu chính: TRÌNH DIỄN, hình ảnh đẹp, chạy local (Windows 10, Python 3.14, trình duyệt thường), tự cập nhật, không tốn token. Thêm: chat và duyệt chốt ngay trên màn hình.
- Hạ tầng thu dữ liệu (hook + `events.jsonl`) đã có và đã test.

## 2. Phạm vi
**Trong phạm vi**
- Server local + trang web: mặt bằng 2D 8 phòng theo thứ tự quy trình, bàn Team Lead, phòng PM; trạng thái, thời gian bắt đầu/kết thúc/thời lượng, nhật ký hoạt động, dòng thời gian, token/model mỗi vai, tiến độ từ STATUS.md.
- Hiệu ứng trình diễn bắt buộc: phòng đang làm sáng đèn, phòng xong đóng dấu hanko 「済」, hồ sơ feature di chuyển giữa các phòng.
- Khung chat trên giao diện (PM gõ, Team Lead nhận qua hộp thư; hiện lại trả lời).
- Khung xác nhận ở phòng PM khi tới chốt duyệt (nút "Duyệt" + ô góp ý).

**Ngoài phạm vi**
- Deploy, cloud, đăng nhập/phân quyền.
- Bấm chạy/dừng agent từ dashboard; dashboard không tự gọi agent.
- Sửa hook.py/cấu hình hook (có sẵn).
- Quy đổi token ra tiền.
- Chat thời gian thực khi terminal Claude Code đã đóng.

## 3. Input – Output
**Input (đều đọc bằng polling file, không gọi model)**
1. `events.jsonl` (mỗi dòng 1 JSON, `ts` epoch giây): `hook_event_name`, `session_id`, `cwd`, `agent_id`, `agent_type`, `tool_name`, `tool_use_id`, `tool_input` (subagent_type, description, file_path...), `tool_response` (agentId, status, isAsync), `agent_transcript_path`, `prompt`, `last_assistant_message` (cắt 600 ký tự).
2. `docs/rd/<feature>/STATUS.md` (bảng bước/vai/trạng thái/ngày/ghi chú; dòng ⛔ là chốt duyệt).
3. Transcript subagent `…\subagents\agent-<id>.jsonl`: `message.usage`, `message.model`.
4. Tin PM gõ trên giao diện (chat, nút Duyệt, góp ý).

**Output**
- Màn hình 2D như mục 2; khung chat (tin PM + trả lời Team Lead lấy từ sự kiện `Stop.last_assistant_message`); khung xác nhận chốt duyệt (tóm tắt + link file cần duyệt).
- Một file hộp thư `inbox.jsonl` trong repo (gitignore): mỗi dòng 1 tin PM (thời điểm, loại chat/duyệt/góp ý, nội dung, feature nếu có). Đây là thứ DUY NHẤT dashboard được ghi.

## 4. Business rules
| ID | Rule | Nguồn |
|---|---|---|
| BR-01 | 8 vai theo thứ tự rd-1-brse-ba → … → rd-8-devops; thứ tự phòng lấy từ số trong `agent_type`. | Khách; rd-pipeline |
| BR-02 | Vai "đang làm" từ `SubagentStart` đến `SubagentStop` cùng `agent_id`; chưa có Stop = đang làm. | Hook thật |
| BR-03 | Thời lượng = ts(Stop) − ts(Start); chưa Stop thì tính tới hiện tại. | Khách; hook |
| BR-04 | Sự kiện có `agent_id` là của subagent; không có là của phiên chính (Team Lead). | Khách (ghi chú hook) |
| BR-05 | Tool đang chạy = PreToolUse chưa có PostToolUse cùng `tool_use_id`. | Hook thật |
| BR-06 | Phiên chính gọi vai bằng PreToolUse `Agent` (`subagent_type`, `description`); PostToolUse Agent có `tool_response.agentId` để nối với `agent_id` của SubagentStart. | Khách; hook thật |
| BR-07 | Agent có thể chạy nền: PostToolUse Agent phát ngay (`async_launched`); chỉ SubagentStop mới báo xong. | events.jsonl (agent a4d6…) |
| BR-08 | Quy trình mỗi lúc chỉ 1 vai; thấy 2 vai cùng "đang làm" thì hiển thị cảnh báo, không che giấu. | rd-pipeline |
| BR-09 | Một vai có thể chạy nhiều lượt (vòng sửa tối đa 3): hiển thị theo lượt, không đè lượt cũ. | rd-pipeline |
| BR-10 | Vai 4 (AI/OCR) có thể bị bỏ qua: hiển thị "bỏ qua" khi STATUS nói vậy. | rd-pipeline |
| BR-11 | Ba chốt ⛔ (duyệt requirement, duyệt thiết kế, user tự deploy) hiển thị ở phòng PM; trạng thái lấy từ STATUS.md. | Khách; rd-pipeline |
| BR-12 | Feature suy ra từ đường dẫn `docs/rd/<feature>/` trong `file_path` của tool hoặc từ STATUS.md. | Hook thật |
| BR-13 | Token tách 2 số riêng: "token mới" = input + cache_creation + output; "token đọc cache" = cache_read. Mỗi `message.id` chỉ tính 1 lần (message lặp nhiều dòng). Model lấy từ `message.model`. | Khách; Team Lead review |
| BR-14 | Chỉ chạy local (127.0.0.1), tự cập nhật không cần F5, không gửi dữ liệu ra ngoài. | Khách |
| BR-15 | Dashboard KHÔNG sửa repo, STATUS.md, events.jsonl; NGOẠI TRỪ ghi vào file hộp thư `inbox.jsonl`. | PM (Q-09) |
| BR-16 | Log xoay vòng ở 20MB: dashboard phải chịu được file bị thay đột ngột và dòng cuối ghi dở. | hook.py |
| BR-17 | Hiển thị KHÔNG tốn token: chỉ polling file bằng Python thuần; không gọi model/Claude để dựng giao diện hay tóm tắt. | PM |
| BR-18 | Mặt bằng 2D, đèn phòng, hanko 「済」, hồ sơ di chuyển giữa các phòng là yêu cầu BẮT BUỘC; ưu tiên hình thức trình diễn. | PM ("làm màu là chính") |
| BR-19 | Chat: PM gõ trên giao diện (click vào phòng/ô chat) → server ghi 1 dòng vào `inbox.jsonl` → phiên Claude Code chính (Team Lead) theo dõi file này bằng công cụ Monitor và xử lý như tin nhắn của PM. | PM |
| BR-20 | Trả lời của Team Lead lấy từ sự kiện hook `Stop` của phiên chính (`last_assistant_message`, tối đa 600 ký tự) và hiện lại trong khung chat; câu dài sẽ bị cắt. | Hook thật; PM |
| BR-21 | Giới hạn chat: terminal Claude Code phải đang mở; tin chỉ được xử lý khi Team Lead rảnh (không chen giữa một bước đang chạy). Giao diện phải báo trạng thái tin: "đã gửi / đã được nhận / đã trả lời". | Giới hạn kỹ thuật; PM |
| BR-22 | Khi STATUS ở dòng ⛔, phòng PM hiện khung xác nhận: tóm tắt + link file cần duyệt, nút "Duyệt" và ô góp ý; bấm nút = ghi tin "duyệt"/góp ý vào `inbox.jsonl` như BR-19. Biểu ngữ nổi bật, không âm thanh. | PM; Q-05 |
| BR-23 | Tin "duyệt" từ nút chỉ có hiệu lực khi Team Lead xác nhận lại bằng sự kiện/STATUS; dashboard không tự đổi STATUS (BR-15). | Hệ quả BR-15, rd-pipeline (duyệt do người) |

## 5. Giả định, phụ thuộc, rủi ro
**Giả định**
- A-01: Một người dùng, một máy; bind localhost là đủ bảo mật.
- A-02: Chỉ Python stdlib + trình duyệt, không cần internet/CDN; đồ họa tự vẽ.
- A-03: Dữ liệu cũ trước khi hook bật không cần dựng lại.
- A-04: `prototype/server_draft.py` chỉ tham khảo, chưa review/test.
- A-05: Thiếu/muộn sự kiện hook không được làm sập dashboard (hiển thị "không rõ").
- A-06: STATUS.md là bảng ghi đè (~10 dòng/feature, mỗi feature 1 file), không phình theo thời gian. `events.jsonl` chỉ dashboard đọc, agent không đọc nên không tốn token; xoay vòng 20MB (giữ thêm `.old`).
- A-07: Quyết định đã chốt (PM chấp nhận phương án đề xuất): mặc định hiện feature hoạt động gần nhất + ô chọn feature/phiên (Q-01); vai quá 30 phút không có sự kiện → nhãn "có thể đã dừng", không coi là xong (Q-02); xem lại lịch sử trong phạm vi log hiện có + `.old` (Q-03); nhật ký hiện tóm tắt tool + tên file, nội dung prompt ẩn, bấm mới mở (Q-04); chỉ hiện số token và model, không quy USD (Q-06); khởi động bằng `python server.py`, tự mở trình duyệt, cổng 4777, đổi được bằng tham số (Q-08).

**Phụ thuộc**
- D-01: Hook còn bật trong `~/.claude/settings.json`, `hook.py` giữ định dạng.
- D-02: STATUS.md theo đúng mẫu rd-pipeline.
- D-03: Transcript con còn trên đĩa để đọc token.
- D-04: Phiên chính (Team Lead) phải khởi chạy Monitor trên `inbox.jsonl` thì chat/duyệt mới đến nơi; cần ghi nhớ bước này vào quy trình/hướng dẫn.

**Rủi ro**
- R-01 (cao): Nhiều phiên/repo ghi chung một log, feature phải suy ra từ đường dẫn → dễ trộn. Tách theo session/feature.
- R-02 (cao): Agent chạy nền không có Stop (chết/đóng phiên) → treo "đang làm"; xử lý bằng nhãn A-07.
- R-03 (trung bình): Log/transcript lớn, xoay vòng, dòng cuối ghi dở; đọc lại toàn bộ mỗi lần sẽ chậm (BR-16).
- R-04 (trung bình): Chat phụ thuộc Team Lead đang rảnh và Monitor đang chạy; PM gõ mà không thấy trả lời sẽ tưởng hỏng → cần trạng thái tin (BR-21). Trả lời bị cắt 600 ký tự (BR-20).
- R-05 (trung bình): Nút "Duyệt" bấm nhầm/lặp lại; tin cũ trong `inbox.jsonl` bị xử lý lại khi Monitor khởi động lại → cần cách phân biệt tin đã xử lý.
- R-06 (trung bình): Hình thức trình diễn là yêu cầu bắt buộc nên là khối lượng chính; dễ trượt tiến độ nếu hiệu ứng (hồ sơ di chuyển, hanko) làm quá cầu kỳ trên máy yếu. Cần chốt mức hiệu ứng ở thiết kế.
- R-07 (thấp): `prompt`/`last_assistant_message` có thể chứa nội dung riêng tư; hiển thị chat chỉ trên localhost.

## 6. Câu hỏi mở
Không còn câu hỏi chặn thiết kế. Q-01..Q-06, Q-08 đã thành quyết định (A-07), Q-07 thành BR-18, Q-09 thành BR-15. Hai điểm nhỏ để Architect tự chốt và báo lại PM trong spec, không cần hỏi trước:
- Q-10 (nhỏ): Tin trong `inbox.jsonl` gắn với feature đang hiển thị hay là chat chung? Đề xuất: gắn feature đang chọn, kèm `session_id` của phiên chính khi biết.
- Q-11 (nhỏ): Nút "Duyệt" cần xác nhận lần 2 ("Chắc chắn duyệt?") để tránh bấm nhầm không? Đề xuất: có, 1 bước xác nhận.

## 7. So với hệ thống đã có
- Tái sử dụng: `hook.py` (thu sự kiện, xoay vòng, nuốt lỗi), `events.jsonl` có mẫu thật, quy ước STATUS.md.
- `prototype/server_draft.py` (stdlib, ThreadingHTTPServer, cache theo mtime): Architect quyết định dùng lại hay không.
- Mới: máy trạng thái từng vai theo lượt, parse STATUS.md, đọc token transcript, giao diện 2D có hiệu ứng, hộp thư `inbox.jsonl` + chat + khung duyệt (cần Team Lead dùng Monitor). Các agent kiểm toán cũ không liên quan.
- Dữ liệu thật mới ~36 sự kiện, chưa có mẫu đủ 8 vai/nhiều vòng/nhiều phiên; BR-08..10 chưa kiểm chứng.
