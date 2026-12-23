// Browser interaction for cumulative ledger controls. All status transitions are checked on the server.
const trends = {
  added: "신규",
  changed: "변경",
  removed: "소멸",
  same: "동일",
  carried: "미해소",
  legacy: "비교 전",
};
const gateOpen = (x) => x.gate && x.gate.status !== "확인 완료";
const changedFields = {
  qty: "수량",
  price: "단가",
  date: "일자",
  doc: "전표",
  seq: "전표행",
  uom: "단위",
  ref: "참조",
  net: "공급가",
  vat: "세액",
  item: "품명",
  tax_code: "과세",
};
function sourceDates(meta) {
  return (
    table(
      "원장 최초일 최종일 포함(행) 제외(행)",
      Object.keys(kinds)
        .map((k) => {
          const m = meta[k];
          return tr([
            kinds[k],
            m.first_date || "—",
            m.last_date || "—",
            m.included ?? "—",
            m.excluded ?? "—",
          ]);
        })
        .join(""),
    ) + sourceQuantities(meta)
  );
}
function sourceQuantities(meta) {
  const body = Object.keys(kinds)
    .map((k) => {
      const groups = meta[k].quantities;
      if (!groups?.length) {
        return `<tr><td>${kinds[k]}</td><td colspan="4">${groups ? "거래 행 없음" : "단위 집계 미확인"}</td></tr>`;
      }
      return groups
        .map(
          (q) =>
            `<tr data-unit-kind="${k}"><td>${kinds[k]}</td><td>${esc(q.uom || "단위 미입력")}</td><td>${esc(q.all)}</td><td>${esc(q.included)}</td><td>${esc(q.excluded)}</td></tr>`,
        )
        .join("");
    })
    .join("");
  return `<section class="unitSummary"><h3>원단위별 수량</h3><p>반품은 음수로 반영합니다. 단위 환산 전 수량이며, 파일 전체는 기준일 포함분과 마감 후 제외분의 합계입니다.</p><div><table aria-label="원단위별 수량"><thead><tr><th>원장</th><th>원단위</th><th>파일 전체</th><th>기준일 포함</th><th>마감 후 제외</th></tr></thead><tbody>${body}</tbody></table></div></section>`;
}
function ledgerTable(c) {
  if (!c.previous_cut) return "";
  return (
    `<h3>직전 누적 원장과 비교 · ${esc(c.previous_cut)} 기준</h3>` +
    table(
      "원장 추가 변경 삭제",
      Object.keys(kinds)
        .map((k) => {
          const t = c.ledger[k];
          return tr([kinds[k], t.added, t.changed, t.removed]);
        })
        .join(""),
    )
  );
}
function trendCounts(c) {
  return Object.entries(c.counts)
    .map(([k, n]) => `${trends[k]} ${n}`)
    .join("　");
}
function gateSummary(c) {
  if (!c.open) return "";
  return `<button id="gateList" class="attention" type="button">원장 확인 ${c.open}건 보기 ↗</button>`;
}
function movement(d) {
  const key = d.doc
    ? d.doc + (d.seq ? " / " + d.seq : "")
    : d.old_row || d.new_row;
  const values = Object.entries(d.fields)
    .filter(([k]) => Object.hasOwn(changedFields, k))
    .map(
      ([k, pair]) =>
        changedFields[k] +
        " " +
        (d.op === "changed" ? pair.join(" → ") : pair[0] || pair[1] || "—"),
    );
  return `<div class="line"><b>${trends[d.op]} · ${kinds[d.kind]} ${esc(key)}</b><br><small>${esc(values.join(" · "))}</small></div>`;
}
function identity(x) {
  return `<div class="subject"><b>${esc(x.key[1])} / ${esc(x.key[2])}　${esc(x.item || x.key[3])}</b><br><small>${esc(x.key[0])}　·　${esc(x.key[3])}</small></div>`;
}
function controlPanel(x) {
  if (!x.gate && !x.changes?.length) return "";
  const g = x.gate;
  const list = g?.changes || x.changes || [];
  const latest =
    g?.continued_from && x.changes?.length
      ? "<details><summary>이번 배치 변동 " +
        x.changes.length +
        '건</summary><div class="scroll">' +
        x.changes.map(movement).join("") +
        "</div></details>"
      : "";
  const blocked = gateOpen(x);
  const heading = g
    ? g.reasons.join(" · ")
    : (trends[x.trend] || "변경") + " 근거";
  const actionable = blocked && bid === me.latest;
  const actions = !actionable
    ? []
    : me.role === "buyer" && g.status === "원장 확인"
      ? ["요청"]
      : me.role === "finance" && g.status === "확인 요청"
        ? ["반려", "확인"]
        : [];
  return `<section class="checkPanel ${blocked ? "attention" : ""}">
    <strong>${esc(heading)}</strong>
    ${g ? `<p>기준 배치 #${g.origin} · 이전 차액 ${amt(g.old_delta)}${g.old_delta == null ? "" : "원"} · ${esc(g.status)}</p>` : ""}
    ${g?.continued_from ? "<p>앞선 배치의 미해결 사항입니다. 현재 원장과 다시 비교하세요.</p>" : ""}
    ${x.absent ? "<p>현재 원장에 없습니다. 이전 금액은 이번 합계에서 제외했습니다.</p>" : ""}
    ${blocked ? "<p>구매가 정정 사유와 증빙을 제출하고 별도 회계 담당자가 확인해야 해제됩니다.</p>" : ""}
    <details ${blocked ? "open" : ""}><summary>전표 변동 ${list.length}건</summary>
    <div class="scroll">${list.map(movement).join("")}</div></details>
    ${latest}
    ${actions.map((a, i) => button("gate" + i, a === "요청" ? "증빙 제출" : a === "확인" ? "독립 확인" : "증빙 반려", i === actions.length - 1 ? "primary" : "")).join(" ")}
    <div id="proofHistory"></div></section>`;
}
function historyLines(events) {
  return events
    .map((e) => {
      const d = JSON.parse(e.details);
      return `<div class="line"><small>${esc([e.t.slice(0, 16).replace("T", " "), e.user, e.action, d.owner, d.due].filter(Boolean).join(" · "))}</small><br>${esc(d.reason || "")}${d.proof ? " · 증빙 " + esc(d.proof) : ""}</div>`;
    })
    .join("");
}
function wireGate(x) {
  if (!$("gate0")) return;
  const choices = me.role === "buyer" ? ["요청"] : ["반려", "확인"];
  choices.forEach((act, i) => {
    const b = $("gate" + i);
    if (!b) return;
    b.disabled = true;
    b.onclick = () => {
      popup(
        "원장 " + act,
        identity(x) +
          `<p>원장 변경에 대한 확인만 기록합니다. 계산된 차액과 기존 거래의 검토 판정은 유지됩니다.</p>
          <div class="scroll">${$("proofHistory").innerHTML}</div>
          <label>확인 사유<input id="gateReason" maxlength="500"></label>
          <label>증빙 참조<input id="gateProof" maxlength="500"></label>` +
          button("gateSave", "기록 저장", "primary"),
      );
      $("gateSave").onclick = async () => {
        await api("control", {
          bid,
          id: x.id,
          revision: x.gate.revision,
          action: act,
          reason: $("gateReason").value,
          proof: $("gateProof").value,
        });
        dlg.close();
        await restartAt(x.id);
        toast("원장 확인 기록 저장 완료");
      };
    };
  });
}
function countCaption() {
  const unknown = data.rows.filter((x) => x.delta == null);
  const carry = unknown.filter((x) => x.stage === "이월").length;
  const open = unknown.filter(pending).length;
  const c = data.comparison;
  return `<div class="reviewline">
    <span>전체 미확정 ${unknown.length}건　·　미결 ${open}건 / 이월 ${carry}건</span>
    <span title="외부 ERP 통제표와 비교하지 않았습니다.">${esc(c.status)}${c.legacy ? " · 이전 형식, 변동 미검사" : ""}</span>
    ${gateSummary(c)}</div>
    ${c.previous_cut ? `<div class="reviewline"><span>직전 배치 대비　${trendCounts(c)}</span><button id="deltaRows">변동만 보기</button></div>` : ""}`;
}
function viewRows() {
  return [...data.rows, ...(data.missing || [])];
}
function gridDetails(x) {
  const k = x.key;
  const warning = gateOpen(x);
  const why = warning
    ? x.gate.reasons.join(" · ")
    : x.reasons.map((v) => labels[v] || v).join(" · ") || "—";
  const label = warning ? "원장 확인" : x.absent ? "소멸" : states[x.decision];
  const full = [k[1] || "발주 없음", k[2]].filter(Boolean).join(" / ");
  const cell = (main, note) =>
    `<td title="${esc([main, note].filter(Boolean).join(" · "))}"><span>${esc(main)}</span>${note ? `<small>${esc(note)}</small>` : ""}</td>`;
  return `<tr data-id="${x.id}" tabindex="0">
    ${cell(label, x.stage !== label ? x.stage : "")}
    ${cell(why, x.trend === "changed" ? "변경" : "")}
    <td class="amount">${x.absent ? "집계 제외" : amt(x.delta)}</td>
    ${cell(full, k[0])}
    ${cell(x.item || k[3] || "—", x.item ? k[3] : "")}
    ${cell(x.owner || "—")}
    ${cell(x.due || "—")}
    </tr>`;
}
function renderList(wh, part) {
  const compact = !wh && !$("expand").checked;
  const body = part
    .map((x) =>
      compact
        ? gridDetails(x)
        : `<tr data-id="${x.id}" tabindex="0">${(wh
            ? [x.stage, ...x.key, x.item, x.due]
            : [
                x.absent ? "소멸" : states[x.decision],
                gateOpen(x)
                  ? x.gate.reasons.join(" · ")
                  : x.reasons.map((k) => labels[k]).join(" · ") || "—",
                x.absent ? "집계 제외" : amt(x.delta),
                ...x.key.slice(0, 3),
                x.item || x.key[3],
                x.Q,
                x.R,
                x.B,
                "EA",
                x.stage,
                x.owner,
                x.due,
              ]
          )
            .map(
              (v, i) =>
                `<td title="${esc(v)}" class="${i === 2 ? "amount" : ""}">${esc(v)}</td>`,
            )
            .join("")}</tr>`,
    )
    .join("");
  const count = rows.filter((x) => !x.absent);
  const footprint = wh
    ? ""
    : `순차액 ${amt(count.reduce((n, x) => n + (x.delta || 0), 0))}원　·　미확정 ${count.filter((x) => x.delta == null).length}건` +
      (count.length !== rows.length
        ? `　·　소멸 ${rows.length - count.length}건 집계 제외`
        : "");
  const heading = wh
    ? "상태 공급사 발주 행 코드 품목 기한"
    : compact
      ? "판정 사유 차액(원) 발주·행 품목 담당 기한"
      : "판정 사유 차액(원) 공급사 발주 행 품목 발주량 순입고 청구량 단위 검토상태 담당 기한";
  $("list").innerHTML =
    `<div class="foot">선택 범위　<b>${rows.length}건</b>　${footprint}</div>` +
    table(heading, body, compact ? "grid compact" : "grid") +
    `<div class="row foot">50건씩 표시 <span class="end">${page + 1} / ${Math.max(1, Math.ceil(rows.length / 50))}</span>${button("prev", "이전")}${button("next", "다음")}</div>`;
}
function quantityCaption(x) {
  return Number(x.unbilled) < 0
    ? "청구 초과 " + fmt(Math.abs(Number(x.unbilled))) + " EA"
    : "미청구 " + fmt(x.unbilled) + " EA";
}
function filterOnly(scope) {
  dir = "";
  for (const k of ["query", "owner", "vendor"]) $(k).value = "";
  $("scope").value = scope;
  for (const t of $("tags").querySelectorAll("input")) t.checked = false;
  filter();
}
