import { describe, expect, it } from 'vitest'
import { renderMarkdown } from './markdown'

describe('renderMarkdown (CR-02)', () => {
  it('escape <script> thành chữ', () => {
    const h = renderMarkdown('Xin chào <script>alert(1)</script> & "x"', 'f')
    expect(h).not.toContain('<script')
    expect(h).toContain('&lt;script&gt;')
  })
  it('bảng, danh sách, code, tiêu đề', () => {
    const h = renderMarkdown('# Tiêu đề\n\n| A | B |\n|---|---|\n| 1 | `x<y` |\n\n- một\n- **hai**\n\n```\n<b>raw</b>\n```', 'f')
    expect(h).toContain('<h1>Tiêu đề</h1>')
    expect(h).toContain('<table>')
    expect(h).toContain('<td><code>x&lt;y</code></td>')
    expect(h).toContain('<ul><li>một</li><li><b>hai</b></li></ul>')
    expect(h).toContain('<pre><code>&lt;b&gt;raw&lt;/b&gt;</code></pre>')
  })
  it('ảnh chỉ nhận diagrams/*.png', () => {
    expect(renderMarkdown('![a](diagrams/flow.png)', 'my f')).toContain('src="/doc/my%20f/diagrams/flow.png"')
    const bad = renderMarkdown('![a](ht' + 'tp://evil.com/x.png) ![b](javascript:alert(1))', 'f')
    expect(bad).not.toContain('<img')
    expect(bad).not.toContain('evil.com/x.png"')
  })
  it('liên kết không tạo href', () => {
    expect(renderMarkdown('[x](javascript:alert(1))', 'f')).not.toContain('href')
  })
})
