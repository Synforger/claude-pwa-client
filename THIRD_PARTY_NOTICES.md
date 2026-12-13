# Third-Party Notices

claude-pwa-client は以下の OSS に依存している。 全 deps のライセンスは Apache License 2.0 (= 本リポジトリ自体のライセンス) と**互換**で、 GPL / AGPL / SSPL 等の strong copyleft はゼロ。 LGPL (= weak copyleft) は、 任意で入れる電話の会話の部品にだけ含まれる (= [下の説明](#weak-copyleft-説明))。

> `<!-- generated:start -->` と `<!-- generated:end -->` の間の表は `.tooling/generate/gen_third_party_notices.py` が書く (= `task gen-notices`)。 dependency を追加 / 削除 / version bump した時は再生成すること。 印の外の節は手で書き、生成は触らない。

<!-- generated:start -->
| lang | package | version | license | source |
|---|---|---|---|---|
| node | @babel/runtime | 7.29.2 | MIT | [link](https://babel.dev/docs/en/next/babel-runtime) |
| node | @fullcalendar/core | 6.1.22 | MIT | [link](https://fullcalendar.io) |
| node | @fullcalendar/daygrid | 6.1.22 | MIT | [link](https://fullcalendar.io/docs/month-view) |
| node | @fullcalendar/list | 6.1.22 | MIT | [link](https://fullcalendar.io/docs/list-view) |
| node | @fullcalendar/timegrid | 6.1.22 | MIT | [link](https://fullcalendar.io/docs/timegrid-view) |
| node | @protobufjs/aspromise | 1.1.2 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/base64 | 1.1.2 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/codegen | 2.0.5 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/eventemitter | 1.1.1 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/fetch | 1.1.1 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/float | 1.0.2 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/path | 1.1.2 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/pool | 1.1.0 | BSD-3-Clause | [link](https://github.com/dcodeIO/protobuf.js#readme) |
| node | @protobufjs/utf8 | 1.1.2 | BSD-3-Clause | [link](https://github.com/protobufjs/protobuf.js#readme) |
| node | @ricky0123/vad-web | 0.0.31 | ISC | [link](https://github.com/ricky0123/vad) |
| node | @types/debug | 4.1.13 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/debug) |
| node | @types/estree | 1.0.8 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/estree) |
| node | @types/estree-jsx | 1.0.5 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/estree-jsx) |
| node | @types/hast | 3.0.4 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/hast) |
| node | @types/mdast | 4.0.4 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/mdast) |
| node | @types/ms | 2.1.0 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/ms) |
| node | @types/node | 26.6.5 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node) |
| node | @types/prismjs | 1.26.6 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/prismjs) |
| node | @types/react | 19.2.14 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/react) |
| node | @types/unist | 2.0.11 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/unist) |
| node | @types/unist | 3.0.3 | MIT | [link](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/unist) |
| node | @ungap/structured-clone | 1.3.0 | ISC | [link](https://github.com/ungap/structured-clone#readme) |
| node | @xterm/addon-canvas | 0.7.0 | MIT | [link](https://github.com/xtermjs/xterm.js/tree/master#readme) |
| node | @xterm/addon-fit | 0.11.0 | MIT | [link](https://github.com/xtermjs/xterm.js/tree/master#readme) |
| node | @xterm/addon-webgl | 0.19.0 | MIT | [link](https://github.com/xtermjs/xterm.js/tree/master#readme) |
| node | @xterm/xterm | 6.0.0 | MIT | [link](https://github.com/xtermjs/xterm.js#readme) |
| node | bail | 2.0.2 | MIT | [link](https://github.com/wooorm/bail#readme) |
| node | ccount | 2.0.1 | MIT | [link](https://github.com/wooorm/ccount#readme) |
| node | character-entities | 2.0.2 | MIT | [link](https://github.com/wooorm/character-entities#readme) |
| node | character-entities-html4 | 2.1.0 | MIT | [link](https://github.com/wooorm/character-entities-html4#readme) |
| node | character-entities-legacy | 3.0.0 | MIT | [link](https://github.com/wooorm/character-entities-legacy#readme) |
| node | character-reference-invalid | 2.0.1 | MIT | [link](https://github.com/wooorm/character-reference-invalid#readme) |
| node | comma-separated-tokens | 2.0.3 | MIT | [link](https://github.com/wooorm/comma-separated-tokens#readme) |
| node | commander | 15.1.0 | MIT | [link](https://github.com/tj/commander.js#readme) |
| node | csstype | 3.2.3 | MIT | [link](https://github.com/frenic/csstype#readme) |
| node | debug | 4.4.3 | MIT | [link](https://github.com/debug-js/debug#readme) |
| node | decode-named-character-reference | 1.3.0 | MIT | [link](https://github.com/wooorm/decode-named-character-reference#readme) |
| node | dequal | 2.0.3 | MIT | [link](https://github.com/lukeed/dequal#readme) |
| node | devlop | 1.1.0 | MIT | [link](https://github.com/wooorm/devlop#readme) |
| node | escape-string-regexp | 5.0.0 | MIT | [link](https://github.com/sindresorhus/escape-string-regexp#readme) |
| node | estree-util-is-identifier-name | 3.0.0 | MIT | [link](https://github.com/syntax-tree/estree-util-is-identifier-name#readme) |
| node | extend | 3.0.2 | MIT | [link](https://github.com/justmoon/node-extend#readme) |
| node | fault | 1.0.4 | MIT | [link](https://github.com/wooorm/fault#readme) |
| node | flatbuffers | 25.9.23 | Apache-2.0 | [link](https://google.github.io/flatbuffers/) |
| node | format | 0.2.2 | MIT | [link](http://samhuri.net/proj/format) |
| node | guid-typescript | 1.0.9 | ISC | [link](https://github.com/NicolasDeveloper/guid-typescript#readme) |
| node | has-flag | 4.0.0 | MIT | [link](https://github.com/sindresorhus/has-flag#readme) |
| node | hast-util-parse-selector | 4.0.0 | MIT | [link](https://github.com/syntax-tree/hast-util-parse-selector#readme) |
| node | hast-util-to-jsx-runtime | 2.3.6 | MIT | [link](https://github.com/syntax-tree/hast-util-to-jsx-runtime#readme) |
| node | hast-util-whitespace | 3.0.0 | MIT | [link](https://github.com/syntax-tree/hast-util-whitespace#readme) |
| node | hastscript | 9.0.1 | MIT | [link](https://github.com/syntax-tree/hastscript#readme) |
| node | highlight.js | 10.7.3 | BSD-3-Clause | [link](https://highlightjs.org/) |
| node | highlightjs-vue | 1.0.0 | CC0-1.0 | [link](https://github.com/highlightjs/highlightjs-vue#readme) |
| node | html-url-attributes | 3.0.1 | MIT | [link](https://github.com/rehypejs/rehype-minify/tree/main#readme) |
| node | inline-style-parser | 0.2.7 | MIT | [link](https://github.com/remarkablemark/inline-style-parser#readme) |
| node | is-alphabetical | 2.0.1 | MIT | [link](https://github.com/wooorm/is-alphabetical#readme) |
| node | is-alphanumerical | 2.0.1 | MIT | [link](https://github.com/wooorm/is-alphanumerical#readme) |
| node | is-decimal | 2.0.1 | MIT | [link](https://github.com/wooorm/is-decimal#readme) |
| node | is-hexadecimal | 2.0.1 | MIT | [link](https://github.com/wooorm/is-hexadecimal#readme) |
| node | is-plain-obj | 4.1.0 | MIT | [link](https://github.com/sindresorhus/is-plain-obj#readme) |
| node | katex | 0.19.1 | MIT | [link](https://katex.org) |
| node | long | 5.3.2 | Apache-2.0 | [link](https://github.com/dcodeIO/long.js#readme) |
| node | longest-streak | 3.1.0 | MIT | [link](https://github.com/wooorm/longest-streak#readme) |
| node | lowlight | 1.20.0 | MIT | [link](https://github.com/wooorm/lowlight#readme) |
| node | lz-string | 1.5.0 | MIT | [link](http://pieroxy.net/blog/pages/lz-string/index.html) |
| node | markdown-table | 3.0.4 | MIT | [link](https://github.com/wooorm/markdown-table#readme) |
| node | mdast-util-find-and-replace | 3.0.2 | MIT | [link](https://github.com/syntax-tree/mdast-util-find-and-replace#readme) |
| node | mdast-util-from-markdown | 2.0.3 | MIT | [link](https://github.com/syntax-tree/mdast-util-from-markdown#readme) |
| node | mdast-util-gfm | 3.1.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm#readme) |
| node | mdast-util-gfm-autolink-literal | 2.0.1 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm-autolink-literal#readme) |
| node | mdast-util-gfm-footnote | 2.1.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm-footnote#readme) |
| node | mdast-util-gfm-strikethrough | 2.0.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm-strikethrough#readme) |
| node | mdast-util-gfm-table | 2.0.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm-table#readme) |
| node | mdast-util-gfm-task-list-item | 2.0.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-gfm-task-list-item#readme) |
| node | mdast-util-mdx-expression | 2.0.1 | MIT | [link](https://github.com/syntax-tree/mdast-util-mdx-expression#readme) |
| node | mdast-util-mdx-jsx | 3.2.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-mdx-jsx#readme) |
| node | mdast-util-mdxjs-esm | 2.0.1 | MIT | [link](https://github.com/syntax-tree/mdast-util-mdxjs-esm#readme) |
| node | mdast-util-phrasing | 4.1.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-phrasing#readme) |
| node | mdast-util-to-hast | 13.2.1 | MIT | [link](https://github.com/syntax-tree/mdast-util-to-hast#readme) |
| node | mdast-util-to-markdown | 2.1.2 | MIT | [link](https://github.com/syntax-tree/mdast-util-to-markdown#readme) |
| node | mdast-util-to-string | 4.0.0 | MIT | [link](https://github.com/syntax-tree/mdast-util-to-string#readme) |
| node | micromark | 4.0.2 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-core-commonmark | 2.0.3 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-extension-gfm | 3.0.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm#readme) |
| node | micromark-extension-gfm-autolink-literal | 2.1.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-autolink-literal#readme) |
| node | micromark-extension-gfm-footnote | 2.1.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-footnote#readme) |
| node | micromark-extension-gfm-strikethrough | 2.1.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-strikethrough#readme) |
| node | micromark-extension-gfm-table | 2.1.1 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-table#readme) |
| node | micromark-extension-gfm-tagfilter | 2.0.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-tagfilter#readme) |
| node | micromark-extension-gfm-task-list-item | 2.1.0 | MIT | [link](https://github.com/micromark/micromark-extension-gfm-task-list-item#readme) |
| node | micromark-factory-destination | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-factory-label | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-factory-space | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-factory-title | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-factory-whitespace | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-character | 2.1.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-chunked | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-classify-character | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-combine-extensions | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-decode-numeric-character-reference | 2.0.2 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-decode-string | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-encode | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-html-tag-name | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-normalize-identifier | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-resolve-all | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-sanitize-uri | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-subtokenize | 2.1.0 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-symbol | 2.0.1 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | micromark-util-types | 2.0.2 | MIT | [link](https://github.com/micromark/micromark/tree/main#readme) |
| node | ms | 2.1.3 | MIT | [link](https://github.com/vercel/ms#readme) |
| node | onnxruntime-common | 1.30.0 | MIT | [link](https://github.com/Microsoft/onnxruntime#readme) |
| node | onnxruntime-web | 1.30.0 | MIT | [link](https://github.com/Microsoft/onnxruntime#readme) |
| node | parse-entities | 4.0.2 | MIT | [link](https://github.com/wooorm/parse-entities#readme) |
| node | platform | 1.3.6 | MIT | [link](https://github.com/bestiejs/platform.js#readme) |
| node | preact | 10.12.1 | MIT | [link](https://preactjs.com) |
| node | prismjs | 1.30.0 | MIT | [link](https://github.com/PrismJS/prism#readme) |
| node | property-information | 7.1.0 | MIT | [link](https://github.com/wooorm/property-information#readme) |
| node | protobufjs | 7.6.6 | BSD-3-Clause | [link](https://protobufjs.github.io/protobuf.js/) |
| node | react | 19.2.5 | MIT | [link](https://react.dev/) |
| node | react-dom | 19.2.5 | MIT | [link](https://react.dev/) |
| node | react-markdown | 10.1.0 | MIT | [link](https://github.com/remarkjs/react-markdown#readme) |
| node | react-syntax-highlighter | 16.1.1 | MIT | [link](https://github.com/react-syntax-highlighter/react-syntax-highlighter#readme) |
| node | refractor | 5.0.0 | MIT | [link](https://github.com/wooorm/refractor#readme) |
| node | remark-gfm | 4.0.1 | MIT | [link](https://github.com/remarkjs/remark-gfm#readme) |
| node | remark-parse | 11.0.0 | MIT | [link](https://remark.js.org) |
| node | remark-rehype | 11.1.2 | MIT | [link](https://github.com/remarkjs/remark-rehype#readme) |
| node | remark-stringify | 11.0.0 | MIT | [link](https://remark.js.org) |
| node | scheduler | 0.27.0 | MIT | [link](https://react.dev/) |
| node | space-separated-tokens | 2.0.2 | MIT | [link](https://github.com/wooorm/space-separated-tokens#readme) |
| node | stringify-entities | 4.0.4 | MIT | [link](https://github.com/wooorm/stringify-entities#readme) |
| node | style-to-js | 1.1.21 | MIT | [link](https://github.com/remarkablemark/style-to-js#readme) |
| node | style-to-object | 1.0.14 | MIT | [link](https://github.com/remarkablemark/style-to-object#readme) |
| node | supports-color | 7.2.0 | MIT | [link](https://github.com/chalk/supports-color#readme) |
| node | trim-lines | 3.0.1 | MIT | [link](https://github.com/wooorm/trim-lines#readme) |
| node | trough | 2.2.0 | MIT | [link](https://github.com/wooorm/trough#readme) |
| node | undici-types | 8.9.0 | MIT | [link](https://undici.nodejs.org) |
| node | unified | 11.0.5 | MIT | [link](https://unifiedjs.com) |
| node | unist-util-is | 6.0.1 | MIT | [link](https://github.com/syntax-tree/unist-util-is#readme) |
| node | unist-util-position | 5.0.0 | MIT | [link](https://github.com/syntax-tree/unist-util-position#readme) |
| node | unist-util-stringify-position | 4.0.0 | MIT | [link](https://github.com/syntax-tree/unist-util-stringify-position#readme) |
| node | unist-util-visit | 5.1.0 | MIT | [link](https://github.com/syntax-tree/unist-util-visit#readme) |
| node | unist-util-visit-parents | 6.0.2 | MIT | [link](https://github.com/syntax-tree/unist-util-visit-parents#readme) |
| node | vfile | 6.0.3 | MIT | [link](https://github.com/vfile/vfile#readme) |
| node | vfile-message | 4.0.3 | MIT | [link](https://github.com/vfile/vfile-message#readme) |
| node | zwitch | 2.0.4 | MIT | [link](https://github.com/wooorm/zwitch#readme) |
| python | aiohappyeyeballs | 2.7.1 | PSF-2.0 | [link](https://github.com/aio-libs/aiohappyeyeballs) |
| python | aiohttp | 3.14.5 | Apache-2.0 AND MIT | [link](https://github.com/aio-libs/aiohttp) |
| python | aiosignal | 1.4.0 | Apache 2.0 | [link](https://github.com/aio-libs/aiosignal) |
| python | annotated-doc | 0.0.5 | MIT | [link](https://github.com/fastapi/annotated-doc) |
| python | annotated-types | 0.8.0 | MIT | [link](https://github.com/annotated-types/annotated-types) |
| python | anyio | 4.15.1 | MIT | [link](https://anyio.readthedocs.io/en/stable/versionhistory.html) |
| python | attrs | 26.1.0 | MIT | [link](https://www.attrs.org/en/stable/changelog.html) |
| python | certifi | 2026.10.19 | MPL-2.0 | [link](https://github.com/certifi/python-certifi) |
| python | cffi | 2.1.1 | MIT-0 | [link](https://cffi.readthedocs.io/en/latest/whatsnew.html) |
| python | charset-normalizer | 3.5.2 | MIT | [link](https://github.com/jawah/charset_normalizer/blob/master/CHANGELOG.md) |
| python | click | 8.5.0 | BSD-3-Clause | [link](https://github.com/pallets/click/) |
| python | cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | [link](https://github.com/pyca/cryptography) |
| python | fastapi | 0.157.0 | MIT | [link](https://github.com/fastapi/fastapi) |
| python | frozenlist | 1.8.0 | Apache-2.0 | [link](https://github.com/aio-libs/frozenlist) |
| python | h11 | 0.16.0 | MIT | [link](https://github.com/python-hyper/h11) |
| python | http_ece | 1.2.1 | MIT | [link](https://github.com/martinthomson/encrypted-content-encoding) |
| python | httptools | 0.9.0 | MIT | [link](https://github.com/MagicStack/httptools) |
| python | idna | 3.20 | BSD-3-Clause | [link](https://github.com/kjd/idna) |
| python | multidict | 7.1.0 | Apache-2.0 | [link](https://github.com/aio-libs/multidict) |
| python | opentelemetry-api | 1.45.2 | Apache-2.0 | [link](https://github.com/open-telemetry/opentelemetry-python/tree/main/opentelemetry-api) |
| python | propcache | 0.5.4 | Apache-2.0 | [link](https://github.com/aio-libs/propcache) |
| python | psutil | 7.2.2 | BSD-3-Clause | [link](https://github.com/giampaolo/psutil) |
| python | py-vapid | 1.9.6 | MPL-2.0 | [link](https://github.com/mozilla-services/vapid) |
| python | pycparser | 3.11 | BSD-3-Clause | [link](https://github.com/eliben/pycparser) |
| python | pydantic | 2.14.1 | MIT | [link](https://github.com/pydantic/pydantic) |
| python | pydantic_core | 2.50.1 | MIT | [link](https://github.com/pydantic) |
| python | python-dotenv | 1.2.4 | BSD-3-Clause | [link](https://github.com/theskumar/python-dotenv) |
| python | python-multipart | 0.0.32 | Apache-2.0 | [link](https://github.com/Kludex/python-multipart) |
| python | pywebpush | 2.5.0 | MPL-2.0 | [link](https://github.com/web-push-libs/pywebpush) |
| python | PyYAML | 6.0.3 | MIT | [link](https://pyyaml.org/) |
| python | requests | 2.34.2 | Apache-2.0 | [link](https://github.com/psf/requests) |
| python | starlette | 1.9.0 | BSD-3-Clause | [link](https://github.com/Kludex/starlette) |
| python | typing-inspection | 0.4.4 | MIT | [link](https://github.com/pydantic/typing-inspection) |
| python | typing_extensions | 4.16.0 | PSF-2.0 | [link](https://github.com/python/typing_extensions) |
| python | urllib3 | 2.8.0 | MIT | [link](https://github.com/urllib3/urllib3/blob/main/CHANGES.rst) |
| python | uvicorn | 0.54.0 | BSD-3-Clause | [link](https://uvicorn.dev/) |
| python | uvloop | 0.23.0 | MIT License (also Apache-2.0: the package ships LICENSE-APACHE and LICENSE-MIT) | [link](https://github.com/MagicStack/uvloop) |
| python | watchdog | 6.0.0 | Apache-2.0 | [link](https://github.com/gorakhargosh/watchdog) |
| python | watchfiles | 1.3.0 | MIT | [link](https://github.com/samuelcolvin/watchfiles) |
| python | websockets | 17.3 | BSD-3-Clause | [link](https://github.com/python-websockets/websockets) |
| python | yarl | 1.25.1 | Apache-2.0 | [link](https://github.com/aio-libs/yarl) |
<!-- generated:end -->

## Voice call (optional backend) dependencies

`uv sync --extra voice-call` で入れた時だけ加わる部品 (= iPhone の app との声の会話、 `backend/voice_call/`)。 上の Backend の表に在る物は除く。

| Package | License | URL |
|---|---|---|
| aiofiles | Apache Software License | https://github.com/Tinche/aiofiles |
| aioice | BSD-3-Clause | https://github.com/aiortc/aioice |
| aiortc | BSD-3-Clause | https://github.com/aiortc/aiortc |
| av | BSD-3-Clause | https://pyav.basswood-io.com |
| dnspython | ISC | https://www.dnspython.org |
| docopt | MIT License | http://docopt.org |
| docstring_parser | MIT License | https://github.com/rr-/docstring_parser |
| flatbuffers | Apache Software License | https://google.github.io/flatbuffers/ |
| google-crc32c | Apache-2.0 | https://github.com/googleapis/python-crc32c |
| ifaddr | MIT License | https://github.com/pydron/ifaddr |
| jiter | MIT | https://github.com/pydantic/jiter/ |
| llvmlite | BSD-2-Clause AND Apache-2.0 WITH LLVM-exception | http://llvmlite.readthedocs.io |
| loguru | MIT License | https://github.com/Delgan/loguru |
| loudness | MIT | https://github.com/iver56/loudness |
| Markdown | BSD-3-Clause | https://Python-Markdown.github.io/ |
| mpmath | BSD License | http://mpmath.org/ |
| num2words | GNU Library or Lesser General Public License (LGPL) | https://github.com/savoirfairelinux/num2words |
| numba | BSD License | https://numba.pydata.org |
| numpy | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | https://numpy.org |
| onnxruntime | MIT License | https://onnxruntime.ai |
| openai | Apache-2.0 | https://github.com/openai/openai-python |
| opencv-python-headless | Apache Software License | https://github.com/opencv/opencv-python |
| pillow | MIT-CMU | https://python-pillow.github.io |
| pipecat-ai | BSD-2-Clause | https://pipecat.ai |
| protobuf | 3-Clause BSD License | https://developers.google.com/protocol-buffers/ |
| pyee | MIT License | https://github.com/jfhbrook/pyee |
| pylibsrtp | BSD-3-Clause | https://github.com/aiortc/pylibsrtp |
| pyOpenSSL | Apache Software License | https://pyopenssl.org/ |
| resampy | ISC License (ISCL) | https://github.com/bmcfee/resampy |
| sentencex | MIT | https://github.com/wikimedia/sentencex |
| sniffio | Apache Software License; MIT License | https://github.com/python-trio/sniffio |
| soundfile | BSD License | https://github.com/bastibe/python-soundfile |
| soxr | LGPL-2.1-or-later | https://github.com/dofuuz/python-soxr |
| sympy | BSD License | https://sympy.org |
| wait_for2 | Apache-2.0 | https://github.com/Traktormaster/wait-for2 |

## iOS app (`shell/`) dependencies

iPhone の app を作る時だけ使う部品。 Swift Package Manager と npm が取ってきて app に組み込む (= 本リポには同梱しない。
pipecat-client-ios-small-webrtc だけは、 手を入れた写しを `shell/ios/App/Packages/pipecat-client-ios-small-webrtc/` に
同梱する。 上流の LICENSE を同じ folder に置き、 上流との差分は同じ folder の `CPC-PATCHES.md` に並べる)。 ライセンスの原文 (= WebRTC の特許の許諾を含む) は `shell/ios/App/App/Acknowledgements.txt` にまとめて app に同梱する。

| Package | License | URL |
|---|---|---|
| @capacitor/core / @capacitor/ios / @capacitor/cli (= capacitor-swift-pm) | MIT | https://github.com/ionic-team/capacitor |
| pipecat-client-ios | BSD-2-Clause | https://github.com/pipecat-ai/pipecat-client-ios |
| pipecat-client-ios-small-webrtc (= 1.3.0 の写しに手を入れて同梱) | BSD-2-Clause | https://github.com/pipecat-ai/pipecat-client-ios-small-webrtc |
| WebRTC (= stasel/WebRTC が配る Google WebRTC の build) | BSD-3-Clause + WebRTC Additional IP Rights Grant (= build scripts は BSD-3-Clause) | https://github.com/stasel/WebRTC / https://webrtc.org/support/license |

## External services / processes (not bundled)

以下は backend が **subprocess / HTTP で連携**するだけで、 本リポジトリに バンドル / static link されていない。 GPL の copyleft は別プロセス連携には 波及しない (= FSF GPL FAQ 「プロセス分離は通常 derivative work には当たらない」)。

| Component | License | Maintainer | 関係 |
|---|---|---|---|
| Claude Code CLI | Anthropic Commercial Terms | Anthropic | backend が PTY 経由で subprocess 起動 |
| claude-agent-sdk | MIT | Anthropic | Python dependency (= MCP / tool dispatch 経路) |
| Sunshine | GPL-3.0 | LizardByte | Path B 限定、 HTTP / WebRTC 連携 |
| moonlight-web-stream | GPL-3.0 | MrCreativ3001 | Path B 限定、 ユーザが個別 build した web server を `<iframe src="/moonlight/">` で読み込み (= 本リポは source / binary 非同梱、 iframe は separate document context = aggregation) |
| Moonlight (Game Streaming, native client) | GPL-3.0 | Moonlight Game Streaming Project | **使用しない** (= PWA はブラウザ完結、 native client は経路に居ない) |
| Tailscale | BSD-3-Clause (client) | Tailscale Inc. | tailnet 経由配信、 本リポは tailnet 参加のみ |
| VOICEVOX 互換の音声合成 engine (= VOICEVOX ENGINE / AivisSpeech Engine など) | engine による (= LGPL-3.0 ほか) | 各 engine の作者 | 声の機能を使う時だけ、 backend が HTTP で呼ぶ (= 利用者が別に起動する) |
| whisper.cpp (`whisper-server`) | MIT | The ggml authors | 声の機能で聞き取りを使う時だけ、 backend が HTTP で呼ぶ (= 利用者が別に起動する) |
| Smart Turn v3 の model (`smart-turn-v3.2-cpu.onnx`) | BSD-2-Clause | Daily (= Pipecat) | 利用者が取って置いた file を、 backend が画面へそのまま渡す (= 本リポは同梱しない) |

## Source-code adaptations (= 移植・非依存)

以下は npm / pip 経由の依存でなくコードとしての**移植元**。 該当ファイルにはヘッダ末尾に `Adapted from <upstream>, <license>` を明記してあり、 このセクションは上流の copyright 表示 + license 全文を含めることで attribution を完全形にする (= MIT / BSD 系の要件)。

### clsh

- **上流**: [my-claude-utils/clsh](https://github.com/my-claude-utils/clsh)
- **License**: MIT
- **Copyright**: `Copyright (c) 2026 my-claude-utils`
- **移植先**: 以下 4 file の実装は clsh を移植したもの (= 各 file ヘッダに `Adapted from clsh` 記載)
  - `frontend/src/features/terminal/useTerminal.js` (xterm.js lifecycle)
  - `frontend/src/features/ios-native/useKeyboardState.js`
  - `frontend/src/features/ios-native/OnScreenKeyboard.jsx`
  - `frontend/src/_common/keyboard.js` (key → escape sequence 変換)

MIT License 全文:

```
MIT License

Copyright (c) 2026 my-claude-utils

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### smart-turn

- **上流**: [pipecat-ai/smart-turn](https://github.com/pipecat-ai/smart-turn) (= `inference.py`)
- **License**: BSD-2-Clause
- **Copyright**: `Copyright (c) 2024–2025, Daily`
- **移植先**: model への入力の作り方と、 判定の境目 (= 各 file ヘッダに `Adapted from smart-turn` 記載)
  - `frontend/src/features/voice/turn/smartTurn.js`

BSD 2-Clause License 全文:

```
BSD 2-Clause License

Copyright (c) 2024–2025, Daily

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### pipecat

- **上流**: [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat) (= 上流の audio/turn/smart_turn/base_smart_turn.py と audio/vad/vad_analyzer.py)
- **License**: BSD-2-Clause
- **Copyright**: `Copyright (c) 2024–2026, Daily`
- **移植先**: 言い終えの判定に回す流れと、 その既定の時間 (= 各 file ヘッダに `Adapted from pipecat` 記載)
  - `frontend/src/features/voice/turnTaker.js`
  - `frontend/src/features/voice/conversation.js`

BSD 2-Clause License 全文:

```
BSD 2-Clause License

Copyright (c) 2024–2026, Daily

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### transformers

- **上流**: [huggingface/transformers](https://github.com/huggingface/transformers) (= `WhisperFeatureExtractor` と `audio_utils.py`)
- **License**: Apache-2.0 (= 全文は本リポジトリの `LICENSE` と同じ)
- **Copyright**: `Copyright 2018- The Hugging Face team. All rights reserved.`
- **移植先**: Whisper と同じ log-mel の特徴の計算を JavaScript で書き直したもの (= ヘッダに `Adapted from transformers` 記載)
  - `frontend/src/features/voice/turn/whisperFeatures.js`

## Bundled model files

以下は npm package の中に入っている model の file で、 build の出力 (= `dist/assets/voice-<hash>/`) にそのまま写される。

### Silero VAD

- **上流**: [snakers4/silero-vad](https://github.com/snakers4/silero-vad) (= npm の @ricky0123/vad-web が同梱する `silero_vad_v5.onnx`)
- **License**: MIT
- **Copyright**: `Copyright (c) 2020-present Silero Team`

MIT License 全文:

```
MIT License

Copyright (c) 2020-present Silero Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Weak copyleft 説明

**MPL-2.0** (= pywebpush / py-vapid / certifi / pathspec) は file-level weak copyleft。 該当 file 自体を改変した場合のみ改変版を MPL-2.0 で公開する義務があるが、 別 file から import / dynamic link する分には影響しない (= 本リポは import 利用のみで MPL ファイルを改変していない)。

**LGPL** (= num2words / soxr、 それに av が同梱する FFmpeg の library と soundfile が同梱する libsndfile) は、 任意の電話の会話の部品にだけ含まれる。 どれも pip が利用者の環境へ入れ、 Python から動的に読み込む library で、 本リポはこれらを同梱・改変・static link しない。 LGPL の義務 (= 差し替え可能な形で渡す・改変を公開する) が生じるのは、 これらを同梱して配る時だけ。
