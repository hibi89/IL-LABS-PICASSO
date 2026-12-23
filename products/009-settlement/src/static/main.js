const $ = (id) => document.getElementById(id),
  app = $("app"),
  dlg = $("modal"),
  esc = (v) =>
    String(v ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;"),
  fmt = (v) =>
    v == null
      ? "—"
      : Number(v).toLocaleString("ko-KR", { maximumFractionDigits: 5 }),
  amt = (n) => (n == null ? "미확정" : (n > 0 ? "+" : "") + fmt(n)),
  roles = {
    admin: "관리자",
    buyer: "구매",
    warehouse: "창고",
    finance: "회계",
  },
  states = {
    HOLD: "보류",
    REVIEW: "검토",
    OPEN: "대기",
    PARTIAL: "부분",
    MATCH: "일치",
  },
  labels = {
    DUP_RECEIPT: "입고 중복",
    DUP_INVOICE: "청구 중복",
    DUP_ORDER: "발주 중복",
    MISSING_KEY: "연결키 누락",
    AMBIGUOUS: "연결 모호",
    NO_RECEIPT: "입고 없음",
    NO_INVOICE: "청구 없음",
    ORPHAN: "발주 없음",
    QTY: "수량 차이",
    PRICE: "단가 차이",
    VAT_ERROR: "세액 오류",
    NET_ERROR: "공급가 오류",
    UNIT_UNKNOWN: "환산 미등록",
    INVALID_ADJUSTMENT: "정정 오류",
    ORDER_INVALID: "발주 확인",
    OVER_RECEIPT: "초과 입고",
    ROUNDING: "반올림",
  },
  kinds = { orders: "발주", receipts: "입고", invoices: "청구" };
let generation = 0;
let me,
  bid,
  data,
  rows = [],
  active,
  page = 0,
  dir = "",
  timer;
const button = (id, name, cls = "") =>
    `<button class="${cls}" id="${id}">${name}</button>`,
  options = (xs, sel) =>
    xs
      .map(
        ([k, v]) =>
          `<option value="${esc(k)}" ${String(k) === String(sel) ? "selected" : ""}>${esc(v)}</option>`,
      )
      .join(""),
  table = (h, body, cls = "") =>
    `<div class="scroll ${cls}"><table><thead><tr>${h
      .split(" ")
      .map((c) => "<th>" + c + "</th>")
      .join("")}</tr></thead><tbody>${body}</tbody></table></div>`,
  tr = (arr) =>
    "<tr>" + arr.map((v) => "<td>" + esc(v) + "</td>").join("") + "</tr>";
function toast(s) {
  clearTimeout(timer);
  $("notice").textContent = s;
  $("notice").hidden = false;
  timer = setTimeout(() => ($("notice").hidden = true), 5000);
}
function popup(title, html) {
  dlg.innerHTML = `<div class="row"><h2>${title}</h2><button id="close" class="end">닫기</button></div><p id="err" role="alert"></p>${html}`;
  $("close").onclick = () => dlg.close();
  dlg.showModal();
}
window.onunhandledrejection = (e) => {
  const msg = e.reason.message;
  if (dlg.open) {
    $("err").textContent = msg;
    $("err").className = "warn";
    $("err").scrollIntoView();
  } else toast(msg);
};
async function api(op, p = {}) {
  const form = p instanceof FormData;
  const r = await fetch("/api/" + op, {
    method: "POST",
    headers: form
      ? { "X-Desk": "1" }
      : { "X-Desk": "1", "Content-Type": "application/json" },
    body: form ? p : JSON.stringify(p),
  });
  if (r.ok && op === "export") return r;
  const d = await r
    .json()
    .catch(() => ({ error: "요청 실패 · 파일 용량과 형식 확인" }));
  if (r.status === 401) {
    login();
    if (op === "state") return null;
  }
  if (!r.ok) throw Error(d.error);
  return d;
}
function login() {
  generation++;
  dlg.close();
  $("user").textContent = "";
  me = null;
  data = null;
  bid = 0;
  rows = [];
  active = null;
  app.innerHTML = `<form class="card auth"><small>IL LABS　 /　 MATCHDESK</small><h1>구매·입고·정산 대조</h1><p>발주부터 반품까지, 차액의 근거를 확인하세요.</p><br><label>사용자 ID<input required autocomplete="username" id="name"></label><label>비밀번호<input required type="password" autocomplete="current-password" id="pw"></label><button class="primary">로그인</button></form>`;
  app.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    await api("login", { name: $("name").value, password: $("pw").value });
    await start();
  };
}
async function start(id) {
  const g = ++generation;
  const state = await api("state");
  if (g !== generation) return;
  me = state;
  if (!me) return;
  $("user").innerHTML =
    esc(me.name) + "　" + roles[me.role] + "　" + button("exit", "로그아웃");
  $("exit").onclick = async () => {
    await api("logout");
    login();
  };
  if (me.role === "admin") {
    admin();
    return;
  }
  bid = id || me.batches[0]?.id;
  dir = "";
  page = 0;
  active = null;
  const b = me.batches.find((x) => x.id === bid);
  const view = b ? await api("view", { bid }) : { rows: [] };
  if (g !== generation) return;
  data = view;
  const wh = me.role === "warehouse",
    finance = me.role === "finance";
  app.innerHTML = `<div class="row"><div><h1>${wh ? "배정된 입고 확인" : "구매·입고·정산 대조"}</h1><p>단일 회사　/　${b ? "기준일 " + b.cut + "　·　MD-" + b.policy + "　·　저장 " + (data.saved || b.t).slice(0, 16).replace("T", " ") + " KST" : ""}</p></div><div class="row end">${
    b
      ? '<select id="batch" aria-label="배치">' +
        options(
          me.batches.map((t) => [t.id, "#" + t.id + "　" + t.cut]),
          bid,
        ) +
        "</select>"
      : ""
  }${button("reload", "새로고침")}${finance ? button("policy", "정책 검토") + (b ? button("excel", "↓ 전체 엑셀", "primary") : "") : wh ? "" : button("new", "＋ 새 대조", "primary")}</div></div><section id="body"></section>`;
  $("reload").onclick = () => start(bid);
  if (!wh && !finance) $("new").onclick = upload;
  if (finance) $("policy").onclick = policy;
  if (!b) {
    $("body").innerHTML =
      '<p class="card pad">표시할 배치가 없습니다. 구매 담당자가 누적 원장을 등록하고 필요한 항목을 배정하세요.</p>';
    return;
  }
  $("batch").onchange = (e) => start(+e.target.value);
  if (finance) $("excel").onclick = excel;
  const unique = (arr) =>
    options(
      [...new Set(arr.filter(Boolean))].sort().map((v) => [v, labels[v] || v]),
    );
  $("body").innerHTML =
    `${bid !== me.latest ? '<p class="warn">이전 배치 · 읽기 전용</p>' : ""}<div id="metrics"></div><div class="split"><div class="card"><div class="tools row"><select id="scope" aria-label="범위">${options(
      [
        ["pending", "미결"],
        ["all", "전체"],
        ["carry", "잔량 이월"],
        ["late", "기한 초과"],
      ],
      wh ? "all" : "pending",
    )}</select><input id="query" placeholder="발주 · 품목 · 전표 검색" aria-label="검색"><select id="vendor" aria-label="공급사"><option value="">공급사</option>${unique(data.rows.map((x) => x.key[0]))}</select><select id="owner" aria-label="담당"><option value="">담당</option>${unique(data.rows.map((x) => x.owner))}</select>${wh ? "" : button("reasons", "사유 선택")}${button("clear", "초기화")}</div><div id="tags" class="row foot" hidden>${Object.entries(
      labels,
    )
      .filter(([k]) => data.rows.some((x) => x.reasons?.includes(k)))
      .map(
        ([k, v]) => `<label><input type="checkbox" value="${k}">${v}</label>`,
      )
      .join(
        "",
      )}</div><div id="list"></div></div><aside class="card pad detail" id="detail" tabindex="-1"></aside></div>`;
  $("tags").style.display = "none";
  if (!wh) {
    const t = data.total;
    $("metrics").innerHTML =
      "<nav>" +
      [
        ["positive", "초과 청구", amt(t.positive)],
        ["negative", "부족 청구", amt(t.negative)],
        ["net", "순차액", amt(t.net)],
        ["unknown", "미확정", t.unknown + "건"],
      ]
        .map(([k, v, n]) =>
          button(k, '<span class="soft">' + v + "</span><b>" + n + "</b>"),
        )
        .join("") +
      '</nav><div class="row foot">배치 전체 ' +
      t.total +
      "건　·　절대합 " +
      fmt(t.absolute) +
      "원　·　금액 단위 원　·　지급액 아님" +
      button(
        "sources",
        "공급사별 합계 · 제외 " + data.excluded.length + "건",
        "end",
      ) +
      "</div>";
    $("sources").onclick = () =>
      popup(
        "원본 및 마감 후 제외",
        vendorTable() +
          Object.values(data.meta)
            .map(
              (m) =>
                `<p class="over">${esc(m.file)}　${m.count}행<br>${m.sha256}</p>`,
            )
            .join("") +
          table(
            "파일 행 전표 일자",
            data.excluded.map((r) => tr([r.file, r.n, r.doc, r.date])).join(""),
          ),
      );
    $("reasons").onclick = () =>
      ($("tags").style.display =
        $("tags").style.display === "none" ? "flex" : "none");
    for (const key of ["positive", "negative", "net", "unknown"])
      $(key).onclick = () => {
        dir = dir === key ? "" : key;
        $("scope").value = "all";
        filter();
      };
  }
  $("clear").onclick = () => start(bid);
  for (const k of ["query", "scope", "vendor", "owner", "tags"])
    $(k).oninput = filter;
  data.rows.forEach(
    (x) =>
      (x.search = [
        ...x.key,
        x.item,
        ...x.rows.flatMap((r) => [r.doc, r.ref, r.row_id]),
      ]
        .join(" ")
        .toLowerCase()),
  );
  filter();
}
const pending = (x) => !["일치", "종결", "이월"].includes(x.stage);
function vendorTable() {
  const groups = new Map();
  for (const x of data.rows) {
    const v = x.key[0] || "미상",
      d = x.delta,
      g = groups.get(v) || [0, 0, 0, 0, 0];
    if (d == null) g[4]++;
    else {
      g[0] += Math.max(d, 0);
      g[1] += Math.min(d, 0);
      g[2] += d;
      g[3] += Math.abs(d);
    }
    groups.set(v, g);
  }
  return table(
    "공급사 초과 부족 순액 절대합 미확정",
    [...groups].map(([v, g]) => tr([v, ...g.map((n) => fmt(n))])).join(""),
  );
}
function filter() {
  const selected = Array.from(
      $("tags").querySelectorAll(":checked"),
      (i) => i.value,
    ),
    scope = $("scope").value;
  for (const b of document.querySelectorAll("nav button"))
    b.classList.toggle("on", b.id === dir);
  rows = data.rows.filter(
    (x) =>
      (scope === "all" ||
        (scope === "carry"
          ? x.stage === "이월"
          : pending(x) &&
            (scope !== "late" ||
              (x.due &&
                x.due <
                  new Date(Date.now() + 32400000)
                    .toISOString()
                    .slice(0, 10))))) &&
      (!$("vendor").value || x.key[0] === $("vendor").value) &&
      (!$("owner").value || x.owner === $("owner").value) &&
      (!selected.length || selected.some((k) => x.reasons.includes(k))) &&
      (!dir ||
        (dir === "unknown"
          ? x.delta == null
          : dir === "positive"
            ? x.delta > 0
            : dir === "negative"
              ? x.delta < 0
              : x.delta != null)) &&
      x.search.includes($("query").value.toLowerCase().trim()),
  );
  rows.sort(
    (a, b) =>
      Number(b.delta == null) - Number(a.delta == null) ||
      Math.abs(b.delta) - Math.abs(a.delta) ||
      a.key.join().localeCompare(b.key.join()),
  );
  page = 0;
  draw();
}
function draw() {
  const wh = me.role === "warehouse",
    part = rows.slice(page * 50, page * 50 + 50);
  const body = part
    .map(
      (x) =>
        `<tr data-id="${x.id}" tabindex="0">${(wh ? [x.stage, ...x.key, x.item, x.due] : [states[x.decision], x.reasons.map((k) => labels[k]).join(" · ") || "—", amt(x.delta), ...x.key.slice(0, 3), x.item || x.key[3], x.Q, x.R, x.B, "EA", x.stage, x.owner, x.due]).map((v, i) => `<td title="${esc(v)}" class="${i === 2 ? "amount" : ""}">${esc(v)}</td>`).join("")}</tr>`,
    )
    .join("");
  $("list").innerHTML =
    `<div class="foot">선택 범위　<b>${rows.length}건</b>　${wh ? "" : "순차액 " + amt(rows.reduce((n, x) => n + (x.delta || 0), 0)) + "원　·　미확정 " + rows.filter((x) => x.delta == null).length + "건"}</div>` +
    table(
      wh
        ? "상태 공급사 발주 행 코드 품목 기한"
        : "판정 사유 차액(원) 공급사 발주 행 품목 발주량 순입고 청구량 단위 검토상태 담당 기한",
      body,
      "grid",
    ) +
    `<div class="row foot">50건씩 표시 <span class="end">${page + 1} / ${Math.max(1, Math.ceil(rows.length / 50))}</span>${button("prev", "이전")}${button("next", "다음")}</div>`;
  $("prev").disabled = !page;
  $("next").disabled = (page + 1) * 50 >= rows.length;
  $("prev").onclick = () => {
    page--;
    draw();
  };
  $("next").onclick = () => {
    page++;
    draw();
  };
  const list = Array.from($("list").querySelectorAll("[data-id]"));
  list.forEach((r, i) => {
    r.onclick = () => detail(part[i], r);
    r.onkeydown = (e) => {
      if (e.key === "Enter") {
        $("detail").focus();
        return;
      }
      if (["ArrowDown", "ArrowUp"].includes(e.key)) {
        e.preventDefault();
        let el = list[i + (e.key === "ArrowDown" ? 1 : -1)];
        if (el) {
          el.focus();
          el.click();
        }
      }
    };
  });
  if (part.length) detail(part[0], list[0]);
  else $("detail").textContent = "조건에 맞는 항목이 없습니다.";
}

async function detail(x, row) {
  active = x;
  document.querySelector(".chosen")?.classList.remove("chosen");
  row.classList.add("chosen");
  const wh = me.role === "warehouse",
    old = data.previous?.[x.id],
    v = x.rows,
    inv = v.filter((r) => r.source === "invoices" && r.included),
    formula =
      x.delta == null
        ? ""
        : fmt(x.A) +
          " − 반올림(" +
          fmt(x.R) +
          " × " +
          fmt(x.P) +
          ") = " +
          amt(x.delta) +
          "원";
  const can = bid === me.latest && pending(x),
    acts = !can
      ? []
      : wh
        ? x.stage === "담당 확인"
          ? ["회신"]
          : []
        : me.role === "finance"
          ? x.stage === "검토 요청"
            ? [
                "반려",
                ...(x.decision === "REVIEW" && !x.reasons.includes("VAT_ERROR")
                  ? ["종결"]
                  : []),
              ]
            : []
          : x.stage === "검토 요청"
            ? []
            : ["배정", ...(x.stage !== "미검토" ? ["검토 요청"] : [])];
  const info = wh
    ? ""
    : `<p>${x.reasons.map((k) => labels[k]).join(" · ")} ${x.similar ? " · 동일 공급사·날짜·금액 증빙 비교 필요" : ""}</p>${formula ? `<div class="calc"><b>${formula}</b><br>수량분 ${amt(x.quantity)}원　·　가격 및 반올림 ${amt(x.price)}원<br>발주 잔량 ${fmt(x.remaining)} EA　·　미청구 ${fmt(x.unbilled)} EA</div>${table("기준 발주 입고 청구", tr(["수량 EA", x.Q, x.R, x.B]) + tr(["단가", x.P, "—", inv.map((r) => esc(r.unitPrice)).join(" / ")]) + tr(["공급가", fmt(x.ordered), fmt(x.E), fmt(x.A)]) + tr(["세금", v.find((r) => r.source === "orders" && r.included)?.tax_code, "—", fmt(inv.reduce((a, r) => a + Number(r.vat), 0))]))}` : '<div class="hint">미확정 · 합계 제외<br>' + (x.decision === "OPEN" ? "입고·청구 대기" : "원본 증빙을 확인하고 정정 이력을 포함해 다시 대조하세요.") + "</div>"}${old ? "<p>직전 배치 " + esc(states[old[2]] + " · " + old[1] + " · " + amt(old[0]) + (old[0] != null && x.delta != null ? " / 증감 " + amt(x.delta - old[0]) : "")) + "</p>" : ""}`;
  $("detail").innerHTML =
    `<div class="row"><small>${esc(x.key.join("　/　"))}</small><span class="pill end">${x.stage}</span></div><h2>${esc(x.item || "연결 확인")}</h2>${info}<h3>원장 근거　${v.length}행</h3>${table("원장 전표 행 수량 환산EA 일자", v.map((r, i) => `<tr class="${Number(r.qty) < 0 || v.some((z) => z !== r && z.doc && z.doc === r.doc && z.seq === r.seq && z.source === r.source) ? "active" : ""}"><td>${r.included ? kinds[r.source] : "제외"}</td><td>${button("doc" + i, esc(r.doc || r.row_id))}</td><td>${r.n}</td><td>${esc(r.qty + " " + r.uom)}</td><td>${esc(r.ea || "—")}</td><td>${r.date}</td></tr>`).join(""))}<p>전표를 누르면 원본 필드를 확인할 수 있습니다.</p><div class="row">${formula ? button("copy", "산식 복사") : ""}${acts.map((a, i) => button("act" + i, a, i === acts.length - 1 ? "primary" : "")).join("")}</div><div id="history"></div>`;
  $("detail").scrollTop = 0;
  if (window.innerWidth < 1280 && row.matches(":focus"))
    $("detail").scrollIntoView({ block: "nearest" });
  v.forEach(
    (r, i) =>
      ($("doc" + i).onclick = () =>
        popup(
          esc(r.file) + " · " + r.n + "행",
          table(
            "필드 값",
            Object.entries(r)
              .map(([k, v]) => tr([k, v]))
              .join(""),
          ),
        )),
  );
  if (formula)
    $("copy").onclick = async () => {
      await navigator.clipboard.writeText(formula);
      toast("산식 복사 완료");
    };
  acts.forEach((a, i) => ($("act" + i).onclick = () => change(x, a)));
  const ev = await api("events", { bid, id: x.id });
  if (active === x)
    $("history").innerHTML = ev.events
      .map((e) => {
        const d = JSON.parse(e.details);
        return `<div class="line"><small>${esc(e.t.slice(0, 16) + " " + e.user + " · " + e.action + " → " + d.owner + " " + d.due)}</small><br>${esc(d.reason + " " + d.proof)}</div>`;
      })
      .join("");
}
document.onkeydown = (e) => {
  if (e.key === "Escape" && !dlg.open)
    document.querySelector(".chosen")?.focus();
};
function change(x, action) {
  popup(
    action,
    `<p>${esc(x.item)} · ${x.stage} → ${action} · 지급 지시 아님</p>${action === "배정" ? '<label>담당<select id="assign">' + options(me.users.filter((u) => u.role !== "admin").map((u) => [u.name, u.name + " · " + roles[u.role]])) + '</select></label><label>기한<input type="date" id="due"></label>' : ""}<label>사유<input id="reason" maxlength="500"></label><label>증빙 참조<input id="proof" maxlength="500"></label>${button("save", "저장", "primary")}`,
  );
  $("save").onclick = async () => {
    await api("review", {
      bid,
      id: x.id,
      revision: x.revision,
      action,
      reason: $("reason").value,
      proof: $("proof").value,
      owner: $("assign")?.value,
      due: $("due")?.value,
    });
    dlg.close();
    const fields = ["scope", "vendor", "query", "owner"],
      saved = fields.map((k) => $(k).value),
      checks = Array.from(
        $("tags").querySelectorAll(":checked"),
        (c) => c.value,
      ),
      prevDir = dir;
    await start(bid);
    fields.forEach((k, i) => {
      if ($(k)) $(k).value = saved[i];
    });
    dir = prevDir;
    for (const c of $("tags").querySelectorAll("input"))
      c.checked = checks.includes(c.value);
    if (checks.length) $("tags").style.display = "flex";
    filter();
    const pos = rows.findIndex((y) => y.id === x.id);
    if (pos >= 0) {
      page = Math.floor(pos / 50);
      draw();
      const r = document.querySelectorAll("[data-id]")[pos % 50];
      r.click();
      r.scrollIntoView({ block: "nearest" });
    }
    toast("검토 이력 저장 완료");
  };
}
function upload() {
  popup(
    "새 대조",
    `<form id="files"><label>누적 기준일 · 한국 날짜<input type="date" name="cut" required></label>${Object.entries(
      kinds,
    )
      .map(
        ([k, v]) =>
          `<label>${v} 원장 · UTF-8 CSV<input name="${k}" type="file" accept=".csv" required></label>`,
      )
      .join(
        "",
      )}<details><summary>열 이름 직접 매핑</summary><p>원장별 표준 열과 실제 헤더를 JSON으로 지정하세요.</p><input name="mapping" class="wide" placeholder='{"orders":{"po":"발주번호"}}' value="{}"></details><button class="primary">미리보기</button></form><div id="preview"></div>`,
  );
  $("files").oninput = () => ($("preview").innerHTML = "");
  $("files").onsubmit = async (e) => {
    e.preventDefault();
    const form = new FormData($("files"));
    $("preview").innerHTML = "";
    const d = await api("preview", form);
    $("preview").innerHTML =
      `<h3>전체 ${d.total.total}건 · 미확정 ${d.total.unknown}건</h3><p>직전 배치 #${d.previous} · 변경 매핑 ${esc(d.changed.join(", ") || "없음")} · 새 배치는 검토를 초기화합니다.</p>` +
      Object.entries(d.meta)
        .map(
          ([k, m]) =>
            `<details open><summary>${kinds[k]} · ${esc(m.file)} · ${m.count}행 · 원수량 ${esc(m.qty)} ${k === "invoices" ? "공급가 " + fmt(m.net) + " / 세액 " + fmt(m.vat) : ""}</summary>${table(Object.keys(m.mapping).join(" "), m.preview.map((r) => tr(Object.keys(m.mapping).map((f) => r[f]))).join(""))}</details>`,
        )
        .join("") +
      '<label><input type="checkbox" id="yes"> 정정과 반품을 포함한 전체 누적 이력입니다.</label> ' +
      button("confirm", "대조 실행", "primary");
    $("confirm").onclick = async () => {
      if (!$("yes").checked) throw Error("전체 누적 이력 확인 필요");
      form.set("confirmed", "yes");
      form.set("previous", d.previous);
      form.set("signature", d.signature);
      const res = await api("import", form);
      dlg.close();
      await start(res.id);
      toast(res.duplicate ? "기존 배치를 열었습니다." : "대조 완료");
    };
    $("preview").scrollIntoView();
  };
}
function excel() {
  const count = data.rows.filter(pending).length;
  popup(
    count ? "미결 포함 검토본" : "검토본",
    `<p>필터 무관 전체 ${data.rows.length}건 · 미결 ${count}건 · 순차액 ${amt(data.total.net)}원</p><p>요약 / 판정 / 근거 / 조치 / 제외오류</p>${button("download", "5시트 저장", "primary")}`,
  );
  $("download").onclick = async () => {
    const r = await api("export", { bid, version: data.version }),
      a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob());
    a.download = r.headers.get("Content-Disposition").split("filename=")[1];
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    dlg.close();
    await start(bid);
  };
}
function policy() {
  popup(
    "정책 MD-" + me.policy.id,
    "V03 · PACK · 1 BOX = " +
      me.policy.box +
      " EA" +
      me.drafts
        .map(
          (d) =>
            "<p>" +
            esc(d.author + " · " + d.reason + " · " + d.box + " EA") +
            "</p>" +
            button("activate", "새 정책 승인"),
        )
        .join(""),
  );
  if (me.drafts.length)
    $("activate").onclick = async () => {
      await api("activate", { id: me.drafts[0].id });
      dlg.close();
      await start();
    };
}
function admin() {
  app.innerHTML = `<h1>계정과 정책</h1><section class="split"><div class="card pad"><h2>사용자</h2>${table("ID 역할", me.users.map((u) => tr([u.name, roles[u.role]])).join(""))}<p>기존 ID를 입력하면 역할과 비밀번호가 변경됩니다.</p><label>사용자 ID<input id="newuser"></label><label>역할<select id="role">${options(Object.entries(roles), "buyer")}</select></label><label>새 비밀번호 · 12자 이상<input type="password" id="pass"></label>${button("save", "계정 저장", "primary")}</div><div class="card pad"><h2>MD-${me.policy.id} · V03 PACK</h2><p>현재 1 BOX = ${me.policy.box} EA · 미승인 초안 ${me.drafts.length}건</p><label>새 환산 계수<input type="number" id="box"></label><label>제안 사유<input id="reason"></label>${button("draft", "회계 검토 요청")}<h3>복구 관리</h3>${button("backup", "검증 백업 생성")}<pre id="result"></pre></div></section>`;
  $("save").onclick = async () => {
    await api("account", {
      replace:
        me.users.some((u) => u.name === $("newuser").value) &&
        confirm("기존 계정 역할과 비밀번호를 변경할까요?"),
      name: $("newuser").value,
      role: $("role").value,
      password: $("pass").value,
    });
    await start();
  };
  $("draft").onclick = async () => {
    await api("policy", { box: $("box").value, reason: $("reason").value });
    await start();
  };
  $("backup").onclick = async () => {
    $("result").textContent = JSON.stringify(await api("backup"), null, 2);
  };
}
start();
dlg.onclose = () => {
  if (!dlg.open) dlg.replaceChildren();
};
