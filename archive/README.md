# 이전 Product Studio 복구 목록

개명 시점의 전체 이력 129개 커밋을 보존했습니다. 아래 태그에서 과거 자료를 열 수 있습니다. 기존 실험의 보관은 성공 판정을 뜻하지 않습니다.

복구 예시

~~~sh
git fetch origin --tags
git switch -c restore/009-context-check refs/tags/archive/studio/qa/009-context-check
~~~

기존 로컬 사본은 원격 주소를 확인한 뒤 다음 명령으로 갱신합니다.

~~~sh
git remote set-url origin https://github.com/hibi89/IL-LABS-PICASSO.git
git fetch origin --tags
~~~

| 이전 브랜치 | 보관 시점 | 원본 |
|---|---|---|
| main | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/main) | [210c9622](https://github.com/hibi89/IL-LABS-PICASSO/commit/210c9622c95148a034009c1f6b69c4cded8fb866) |
| product/009 | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/product/009) | [ac0aecdd](https://github.com/hibi89/IL-LABS-PICASSO/commit/ac0aecdd36ca4eca0e8e14a9cb30cdb4ff164e45) |
| product/010 | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/product/010) | [14f0d8e3](https://github.com/hibi89/IL-LABS-PICASSO/commit/14f0d8e3108778757bf044edd59227829dbd37f9) |
| qa/009-adaptive-budget | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-adaptive-budget) | [d8b4c034](https://github.com/hibi89/IL-LABS-PICASSO/commit/d8b4c0341c5da35860e7be34db9120b53e4ac46a) |
| qa/009-auto-experiments | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-auto-experiments) | [b3f053d8](https://github.com/hibi89/IL-LABS-PICASSO/commit/b3f053d8e8dbb94a2bf2a0610011b9af19bded19) |
| qa/009-auto-relations | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-auto-relations) | [60e10586](https://github.com/hibi89/IL-LABS-PICASSO/commit/60e10586371d794b871dd9e654970385ce3a748b) |
| qa/009-context-check | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-context-check) | [e6e3d551](https://github.com/hibi89/IL-LABS-PICASSO/commit/e6e3d55103256af3ec54cbdba7bbacb6c397842b) |
| qa/009-event-logic | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-event-logic) | [a96a696e](https://github.com/hibi89/IL-LABS-PICASSO/commit/a96a696eb002e4acc5ad16480947ff20347a8a63) |
| qa/009-multivariable | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-multivariable) | [9888601c](https://github.com/hibi89/IL-LABS-PICASSO/commit/9888601c67513c8ec3a6a5a8119d67244d8b9a77) |
| qa/009-quality-engine-transfer | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/009-quality-engine-transfer) | [03e400b2](https://github.com/hibi89/IL-LABS-PICASSO/commit/03e400b2b86a9e49351109d73759f293eaba94af) |
| qa/010-adaptive-budget | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-adaptive-budget) | [3eb49144](https://github.com/hibi89/IL-LABS-PICASSO/commit/3eb49144a637caff080dc8c715eca1f1555cb15a) |
| qa/010-auto-experiments | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-auto-experiments) | [168f1ccc](https://github.com/hibi89/IL-LABS-PICASSO/commit/168f1ccceb3d38019ab32376d31e6b9d2274c1f9) |
| qa/010-auto-relations | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-auto-relations) | [679bf5e6](https://github.com/hibi89/IL-LABS-PICASSO/commit/679bf5e6ed349e0220f7d55db7022f4228abd737) |
| qa/010-context-check | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-context-check) | [bc369cfa](https://github.com/hibi89/IL-LABS-PICASSO/commit/bc369cfa853a8b8bb2b3f196c7b24e7d9925edd1) |
| qa/010-event-logic | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-event-logic) | [a9461cb2](https://github.com/hibi89/IL-LABS-PICASSO/commit/a9461cb2b38a4ece7ef063215072b6b5d5327acc) |
| qa/010-multivariable | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-multivariable) | [a1cbc866](https://github.com/hibi89/IL-LABS-PICASSO/commit/a1cbc866ae72711f01dc89bdaa65d5ff654cb93a) |
| qa/010-quality-engine-20261224 | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-quality-engine-20261224) | [9e8d43a4](https://github.com/hibi89/IL-LABS-PICASSO/commit/9e8d43a4a23c1f27e10685132c7bfc23dba33aef) |
| qa/010-r4-win98 | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-r4-win98) | [6026025f](https://github.com/hibi89/IL-LABS-PICASSO/commit/6026025f310e53ea211b48a73ace7d0cdfeb7669) |
| qa/010-reason-contract | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/010-reason-contract) | [eda0017c](https://github.com/hibi89/IL-LABS-PICASSO/commit/eda0017ca5bdb9bd0647b25e2fcc7ad43f21301d) |
| qa/autonomous-quality-engine | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/autonomous-quality-engine) | [d1f99d7a](https://github.com/hibi89/IL-LABS-PICASSO/commit/d1f99d7aa65c6eb47df800409b236fb2b230ab4d) |
| qa/selective-transfer | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/selective-transfer) | [761104ac](https://github.com/hibi89/IL-LABS-PICASSO/commit/761104ac9a02fc7fcf4061b53aaea6caf53ad33e) |
| qa/worknova-experience-transfer | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/qa/worknova-experience-transfer) | [ed45664b](https://github.com/hibi89/IL-LABS-PICASSO/commit/ed45664b54e22389b2b22ed7765dd99016223342) |
| research/on-ai | [태그](https://github.com/hibi89/IL-LABS-PICASSO/tree/archive/studio/research/on-ai) | [9b2de33e](https://github.com/hibi89/IL-LABS-PICASSO/commit/9b2de33e4dc5ed6f7a660ee9df29cb027127b20a) |
