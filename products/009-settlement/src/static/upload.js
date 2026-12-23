// Build selectors from server-parsed CSV headers, never from hand-entered syntax.
function upload() {
  popup(
    "새 대조",
    `<p>같은 회사·같은 추출 범위의 누적 원장 세 개를 선택하세요. 파일은 이 PC에서 처리합니다.</p>
    <form id="files">
    <label>누적 기준일 · 한국 날짜<input type="date" name="cut" required></label>
    ${Object.entries(kinds)
      .map(
        ([k, v]) =>
          `<label>${v} 원장 · UTF-8 CSV<input name="${k}" type="file" accept=".csv" required></label>`,
      )
      .join("")}
    <div class="row"><button class="primary" id="peek">미리보기</button>
      <button type="button" id="map">열 연결 및 양식</button></div>
    <div id="links"></div></form><div id="preview"></div>`,
  );
  const form = $("files");
  let info,
    serial = 0;
  const invalidate = () => {
    serial++;
    $("preview").replaceChildren();
    $("err").textContent = "";
    $("err").className = "";
  };
  form.oninput = (e) => {
    invalidate();
    if (e.target.type === "file") {
      info = null;
      $("links").replaceChildren();
    }
  };
  const choose = () => {
    const idx = $("profileSelect").value;
    const source =
      idx === "auto"
        ? null
        : idx === "last"
          ? info.previous
          : info.profiles[Number(idx)].mapping;
    for (const [k, s] of Object.entries(info.schemas)) {
      for (const f of s.fields) {
        const el = $(k + "-" + f.key);
        const selected = source?.[k]?.[f.key] ?? s.suggested[f.key];
        el.value = s.names.includes(selected) ? selected : "";
      }
    }
    validate();
  };
  function validate() {
    const mapping = {},
      warnings = [],
      diff = [];
    const idx = $("profileSelect").value;
    const base =
      idx === "auto" || idx === "last"
        ? info.previous
        : info.profiles[Number(idx)].mapping;
    for (const [k, s] of Object.entries(info.schemas)) {
      const group = (mapping[k] = {});
      const used = new Set();
      for (const f of s.fields) {
        const el = $(k + "-" + f.key),
          val = el.value;
        group[f.key] = val;
        const sample = s.example[s.names.indexOf(val)];
        $(el.id + "-sample").textContent =
          sample === undefined ? "—" : sample || "(빈 값)";
        const before = base[k]?.[f.key];
        if (before && before !== val)
          diff.push(
            kinds[k] +
              " · " +
              f.label +
              "　" +
              before +
              " → " +
              (val || "미연결"),
          );
        const error = !val
          ? "열 누락"
          : used.has(val)
            ? "중복 연결"
            : s.names.includes(f.key) && val !== f.key
              ? "표준 열 불일치"
              : "";
        el.setAttribute("aria-invalid", String(!!error));
        if (error) warnings.push(kinds[k] + " · " + f.label + " " + error);
        used.add(val);
      }
    }
    $("warnings").textContent = warnings.join(" / ");
    $("mappingDiff").textContent = diff.length
      ? "변경 " + diff.length + "건　" + diff.join(" / ")
      : Object.keys(base).length
        ? "기준 양식과 연결이 같습니다."
        : "첫 연결 · 원장별 예시값을 확인하세요.";
    return { mapping, ok: !warnings.length };
  }
  async function ensureInfo(expand) {
    const n = serial;
    if (!info) {
      const res = await api("columns", new FormData(form));
      if (n !== serial || !form.isConnected) return null;
      info = res;
      const profiles = [
        ["auto", "표준 열 자동 연결"],
        ...(Object.keys(info.previous).length
          ? [["last", "직전 배치 양식"]]
          : []),
        ...info.profiles.map((p, i) => [String(i), p.name]),
      ];
      $("links").innerHTML =
        `<details id="mapping"><summary>열 연결 · 저장한 양식</summary>
        <label>불러오기<select id="profileSelect">${options(profiles, "auto")}</select></label>
        <p>열 이름과 첫 행의 값을 확인하세요. 원장별로 한 열을 한 번만 선택합니다.</p>
        ${Object.keys(kinds)
          .map((k) => {
            const s = info.schemas[k];
            return `<details class="ledgerMap" ${k === "orders" ? "open" : ""}><summary>${kinds[k]} · ${s.fields.length}개 필수 열</summary>
          ${s.fields
            .map(
              (
                f,
              ) => `<label class="mapLine"><span>${esc(f.label)}<small>${esc(f.key)}</small></span>
              <select aria-label="${kinds[k]} ${esc(f.label)}" id="${k}-${f.key}">${options([["", "열 선택"], ...s.names.map((v) => [v, v])], "")}</select>
              <span class="sample" id="${k}-${f.key}-sample"></span></label>`,
            )
            .join("")}</details>`;
          })
          .join("")}
        <p id="mappingDiff" class="over"></p><p id="warnings" class="warn over" role="alert"></p>
        <label>새 양식 이름 · 선택 입력<input name="profile" id="profileName" maxlength="64" placeholder="대조 실행 시 이 PC에 저장"></label>
        <button class="primary" type="submit">연결한 열로 미리보기</button></details>`;
      $("profileSelect").onchange = choose;
      $("links").onchange = (e) => {
        if (e.target.tagName === "SELECT") validate();
      };
      choose();
    }
    const check = validate();
    $("mapping").open = expand || !check.ok;
    if ($("mapping").open) $("mapping").scrollIntoView({ block: "start" });
    if (!check.ok) {
      const field = $("mapping").querySelector('[aria-invalid="true"]');
      field.closest("details").open = true;
      if (!expand) throw Error($("warnings").textContent);
    }
    return check.mapping;
  }
  $("map").onclick = async () => {
    if (form.reportValidity()) await ensureInfo(true);
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    invalidate();
    const n = serial;
    const mapping = await ensureInfo(false);
    if (!mapping || serial !== n || !form.isConnected) return;
    const input = new FormData(form);
    input.set("mapping", JSON.stringify(mapping));
    const d = await api("preview", input);
    if (serial !== n || !form.isConnected) return;
    const preview = $("preview");
    const last = d.previous ? "직전 배치 #" + d.previous : "첫 배치";
    preview.innerHTML = `<h3>기준일 ${esc(d.cut)} · 대조 ${d.total.total}건 · 미확정 ${d.total.unknown}건</h3>
      ${sourceDates(d.meta)}
      <p class="over">${last} · 열 연결 변경 ${esc(d.changed.map((k) => kinds[k]).join(", ") || "없음")} · 원천 대조 미확인</p>
      ${ledgerTable(d.comparison)}
      ${
        d.empty
          ? '<p class="warn" role="alert">기준일에 포함된 거래가 없습니다. 날짜와 원장을 확인하세요. 일반 검토본을 만들 수 없습니다.</p>'
          : d.duplicate
            ? "<p>같은 원장입니다. 현재 배치와 검토 이력을 유지합니다.</p>"
            : `<p>${trendCounts(d.comparison)} · 새 배치는 승인을 승계하지 않습니다.</p>
          ${d.open ? `<p class="warn over">원장 확인 ${d.open}건 · 구매 증빙과 별도 회계 확인이 필요합니다.<br>${d.warning_keys.map((k) => esc(k.join(" / "))).join("<br>")}</p>` : ""}`
      }
      ${Object.entries(d.meta)
        .map(
          ([k, m]) =>
            `<details><summary>${kinds[k]} · ${esc(m.file)} · ${m.count}행 · 원수량 ${esc(m.qty)} ${k === "invoices" ? "공급가 " + fmt(m.net) + " / 세액 " + fmt(m.vat) : ""}</summary>${table(Object.keys(m.mapping).join(" "), m.preview.map((r) => tr(Object.keys(m.mapping).map((f) => r[f]))).join(""))}</details>`,
        )
        .join("")}
      ${d.empty ? "" : '<label><input type="checkbox" id="yes"> 정정과 반품을 포함한 전체 누적 이력입니다.</label> ' + button("confirm", d.duplicate ? "현재 배치 열기" : "대조 실행", "primary")}`;
    preview.scrollIntoView({ block: "start" });
    if (d.empty) return;
    $("confirm").onclick = async (e) => {
      if (!$("yes").checked) throw Error("전체 누적 이력 확인 필요");
      const submit = e.currentTarget;
      submit.disabled = true;
      input.set("confirmed", "yes");
      input.set("previous", d.previous);
      input.set("signature", d.signature);
      try {
        const res = await api("import", input);
        if (!form.isConnected) return;
        dlg.close();
        await start(res.id);
        toast(res.duplicate ? "기존 배치를 열었습니다." : "대조 완료");
      } finally {
        submit.disabled = false;
      }
    };
  };
}
