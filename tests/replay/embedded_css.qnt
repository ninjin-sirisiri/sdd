// Generated from ../../docs/sdd/specs/2026-12-31-html-embedded-css-design.md by quint-spec. Do not edit.
module embedded_css {
  type State = {
    auto: bool,
    md: int, css: int,
    body: int, text: int, digest: int, style: int,
    cMd: int, cBody: int, cText: int, cDigest: int, cStyle: int,
    mainWrote: bool, finishRefused: bool, restyledStale: bool,
    textCommittedAlone: bool, styleCommittedAlone: bool, oldCssCommitted: bool
  }

  var s: State

  action init = {
    nondet a = Set(true, false).oneOf()
    s' = {
      auto: a,
      md: 0, css: 0,
      body: 0, text: 0, digest: 0, style: 0,
      cMd: 0, cBody: 0, cText: 0, cDigest: 0, cStyle: 0,
      mainWrote: false, finishRefused: false, restyledStale: false,
      textCommittedAlone: false, styleCommittedAlone: false, oldCssCommitted: false
    }
  }

  action editMarkdown = all { s.md < 2, s' = { ...s, md: s.md + 1 } }

  action editCss = all { s.css < 2, s' = { ...s, css: s.css + 1 } }

  // 自動作成が無効なとき、AI が本文を保存する。古い内容のこともある。
  action saveBody = all {
    not(s.auto),
    s.digest != s.md,
    s.text < 3,
    nondet b = 0.to(s.md).oneOf()
    s' = { ...s, body: b, text: s.text + 1, digest: -1, mainWrote: true }
  }

  action finish = all {
    not(s.auto),
    s.body == s.md,
    s' = { ...s, digest: s.md, style: s.css }
  }

  action refuseFinish = all {
    not(s.auto),
    s.body != s.md,
    s' = { ...s, finishRefused: true }
  }

  // 自動作成が有効なとき、HTML worker が作る。人が頼んだ作り直しも含む。
  action workerSave = all {
    s.auto,
    s.text < 3,
    s' = { ...s, body: s.md, text: s.text + 1, digest: s.md, style: s.css }
  }

  action restyle = all {
    s.digest != -1,
    s.style != s.css,
    s' = { ...s, style: s.css, restyledStale: s.restyledStale or s.digest != s.md }
  }

  action record = s' = {
    ...s,
    cMd: s.md, cBody: s.body, cText: s.text, cDigest: s.digest, cStyle: s.style,
    textCommittedAlone: s.textCommittedAlone or (s.md == s.cMd and s.text != s.cText),
    styleCommittedAlone: s.styleCommittedAlone or (s.md == s.cMd and s.style != s.cStyle),
    oldCssCommitted: s.oldCssCommitted or s.style != s.css
  }

  action commitPair = all { s.md != s.cMd, s.digest == s.md, record }

  action commitStyleOnly = all {
    s.md == s.cMd,
    s.digest == s.cDigest,
    s.text == s.cText,
    s.style != s.cStyle,
    record
  }

  action rest = s' = s

  action step = any {
    editMarkdown, editCss, saveBody, finish, refuseFinish,
    workerSave, restyle, commitPair, commitStyleOnly, rest
  }
  invariant currentDigestMeansCurrentBody = s.digest == s.md implies s.body == s.md
  observation oldBodyWasRefused = s.finishRefused
  invariant restyleKeepsStale = s.digest == s.md implies s.body == s.md
  observation stalePageWasRestyled = s.restyledStale and s.digest != s.md
  invariant committedPageIsCurrent = s.cBody == s.cMd and s.cDigest == s.cMd
  observation stalePageWaits = s.digest != s.md and s.cMd > 0
  invariant textNeverCommittedAlone = not(s.textCommittedAlone)
  observation textChangedAlone = s.md == s.cMd and s.digest == s.md and s.text != s.cText
  observation styleCommitted = s.styleCommittedAlone
  invariant oldCssIsStillCurrentContent = s.oldCssCommitted implies s.cBody == s.cMd
  observation committedWithOldCss = s.oldCssCommitted
  invariant mainNeverWritesInAuto = not(s.auto and s.mainWrote)
  observation workerWrote = s.auto and s.text > 0
}
