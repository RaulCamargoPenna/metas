import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const html = readFileSync('index.html', 'utf8')

describe('Google Tag Manager installation', () => {
  it('loads the requested container once and initializes dataLayer near the start of head', () => {
    const head = html.split('<head>')[1].split('</head>')[0]
    expect(head).toMatch(/^\s*<script async src="https:\/\/www\.googletagmanager\.com\/gtm\.js\?id=GTM-538DRCLF"><\/script>/)
    expect(head).toContain('window.dataLayer = window.dataLayer || [];')
    expect(head).toContain("gtag('js', new Date());")
    expect(html.match(/googletagmanager\.com\/gtm\.js\?id=GTM-538DRCLF/g)).toHaveLength(1)
  })
})
