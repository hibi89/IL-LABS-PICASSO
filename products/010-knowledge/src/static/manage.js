import {$,state,h,icon,button,small,option,field,check,box,empty,heading,submit,cancel,notice,modal,close,
  api,values,put,stamp,fmt,fileBody,getLabel} from "./view.js";

const statusName={PENDING:"승인 대기",APPROVED:"게시 완료",CANCELLED:"취소",REJECTED:"반려",STALE:"기준판 변경"};
const names=["clauses.csv","links.csv","terms.csv"];
const cardinality={rows:"원문",edges:"개정 연결",terms:"승인 용어",changed:"업무 변경",risk:"별도 확인"};
const kind={SAME:"승계",MERGE:"통합",SPLIT:"분할",ADD:"신설",DROP:"폐지"};
const attr={id:"ID",doc:"규정",version:"판본",lineage:"계보",number:"번호",title:"제목",text:"본문",owner:"담당",
 locator:"원본 위치",published:"공지",start:"시행",end:"종료",state:"상태",acl:"열람군",topic:"업무",event:"사건",scope:"대상",
 fact:"항목",value:"값",unit:"단위",review:"검토",old_id:"이전",new_id:"이후",kind:"연결",effective:"효력",term:"검색어",manual:"검토 업무",notice:"공지 근거"};
const actionName={grant:"열람군 확대",enable:"계정 재개",allow:"제한 해제"};
export async function manage(){
  const generation=++state.request;
  state.upload=null;state.preview=null;state.detail=null;
  const q=await api("queue");
  if(generation!==state.request)return;
  state.base=q.base;
  const edit=state.profile.role==="editor", grants=edit?null:await api("grants");
  if(generation!==state.request)return;
  put("main",h`${heading(edit?"자료 등록":"게시 심사",edit?"세 원장을 함께 검증합니다. 별도 승인 전까지 기존 승인본을 사용합니다.":"제출 자료와 변경 내역을 대조하고 확인한 묶음만 게시하세요.",button("reload","새로고침","refresh"))}
  <div id="error" role="alert"></div>
  ${edit?h`<form class="upload" id="upload">
    <div class="between"><div><h2>전량 원장 선택</h2>
    <p>UTF-8 CSV · clauses.csv, links.csv, terms.csv</p></div>${submit("원장 검증","shield")}</div>
    <input type="file" name="files" aria-label="원장 3개 선택" accept=".csv" multiple required>
  </form>`:q.backup_due?box("게시를 승인하려면 운영자가 최신 백업을 별도 매체에서 확인해야 합니다.",true):""}
  <div id="preview"></div>
  <div class="panel-title"><h2>${edit?"내 제출 이력":"심사 목록"} <span class="count">${q.items.length}</span></h2><span>${q.base?"현재 승인본 "+q.base.slice(0,8):"첫 게시 전"}</span></div>
  ${q.items.length?h`<div class="table-wrap border"><table>
    <thead><tr><th>심사 상태</th><th>제출자</th><th>제출 시각</th><th>원문</th><th>변경</th><th>별도 확인</th><th>대조</th></tr></thead>
    <tbody>${q.items.map(i=>h`<tr><td><b>${statusName[i.status]}</b></td><td>${i.author}</td><td>${stamp(i.at)}</td>
     <td>${i.rows}</td><td>${i.changes}</td><td>${i.risk}</td><td>${button("open-request","상세","folder","flat",i.id)}</td></tr>`)}</tbody></table></div>`:
    empty("검토할 원장이 없습니다.",edit?"원장을 선택하면 변경 전후와 검토할 항목이 표시됩니다.":"담당자가 제출하면 이곳에서 검토하세요.")}
  ${grants?.pending.length?h`<section class="card"><h2>권한 확대 요청</h2>${grants.pending.map(v=>h`<div class="between padded">
    <div>${v.target} · ${actionName[v.action]} ${v.group||Object.values(v.rule||{}).join(" / ")}<p>${v.author} · ${v.reason}</p></div>
    ${button("access-review","검토","approve","",v.id)}</div>`)}</section>`:""}`);
  if(edit)$("upload").elements.files.onchange=()=>{state.upload=state.preview=null;state.request++;put("preview","");put("error","")};
}
function cell(value){
  if(!value)return "—";
  return h`<div class="cell-content">${Object.entries(value).map(([k,v])=>Object.hasOwn(attr,k)&&v!==""?
    h`<span><small>${attr[k]}</small>${typeof v==="object"?Object.values(v).join(" · "):v}</span>`:"")}</div>`;
}
function deltaRow(c){
  return h`<tr><td><b>${c.kind}</b><p>${c.risk.join(" · ")}</p></td><td>${cell(c.before)}</td><td>${cell(c.after)}</td></tr>`;
}
function sections(data){
  const id=data.request?"":"draft-";
  const c=data.counts;
  return h`<div class="stats">${Object.entries(cardinality).map(([k,title])=>h`<div><small>${title}</small><b>${fmt(c[k])}</b></div>`)}</div>
    <p>열람군　${data.groups.join(" · ")}　/　검토 전용　${data.manual.join(" · ")||"없음"}</p>
    <details class="summary-box" ${data.warnings.length?"open":""}><summary>검토 지점　${data.warnings.length}건</summary>
      <div class="warning-list">${data.warnings.map(w=>h`<div>${icon("info",14)} ${w.reason} <b>${w.ids.join(" · ")}</b></div>`)}</div></details>
    <details class="summary-box"><summary>신규·변경·소실 대조　${c.changed}건</summary>
      <div class="paginator"><input aria-label="변경 내역 필터" id="${id}delta-filter" placeholder="ID, 조 번호, 제목, 내용 검색" autocomplete="off">
       ${button("delta-prev","이전")}<span id="${id}delta-page"></span>${button("delta-next","다음")}</div>
      <div class="table-wrap changes"><table><thead><tr><th>구분</th><th>이전 승인본</th><th>제출 원장</th></tr></thead><tbody id="${id}deltas"></tbody></table></div></details>
    <details class="summary-box"><summary>검증된 원문과 연결 찾기</summary>
     <form id="${id}inspect" class="inline-search"><input name="id" placeholder="정확한 조항 ID" aria-label="제출 조항 ID" required>${submit("원장 대조","search")}</form>
     <div id="${id}inspection"></div></details>
    <details class="summary-box"><summary>원본 SHA-256</summary>${Object.entries(data.hashes).map(([k,v])=>h`<p>${k} <code>${v}</code></p>`)}</details>`;
}
function wire(data){
  const key=data.request?"":"draft-";
  if(key)state.preview=data;else state.detail=data;
  $(key+"delta-filter").oninput=()=>deltas(key,0);
  deltas(key,0);
}
function deltas(key,page){
  const deck=key?state.preview:state.detail;
  const term=$(key+"delta-filter").value.toLocaleLowerCase().trim(), raw=deck.changes;
  const all=term?raw.filter(v=>JSON.stringify(v).toLocaleLowerCase().includes(term)):raw;
  const end=Math.max(1,Math.ceil(all.length/20));
  deck.page=Math.max(0,Math.min(page,end-1));
  put(key+"delta-page",(deck.page+1)+" / "+end);
  put(key+"deltas",all.slice(deck.page*20,deck.page*20+20).map(deltaRow));
}
function step(el,dir){
  if(el.closest("#preview"))deltas("draft-",state.preview.page+dir);
  else deltas("",state.detail.page+dir);
}
async function preview(form){
  const n=++state.request;
  const items=Array.from(form.elements.files.files);
  if(items.length!==3||names.some(k=>!items.find(f=>f.name===k)))throw new Error("세 파일을 함께 선택하세요. 파일명을 확인하세요.");
  if(items.some(f=>f.size>16777216))throw new Error("파일당 최대 16 MiB입니다.");
  const files={};
  for(const file of items)files[file.name]=await fileBody(file);
  if(n!==state.request)return;
  const data=await api("preview",{base:state.base,files});
  if(n!==state.request)return;
  state.upload=files;
  put("preview",h`<section class="card"><h2>게시 전 검증</h2>${sections(data)}
    <form id="send" class="flow">
    ${Object.keys(data.prior_notices).length?box("동일한 신설·폐지 연결에는 이전에 승인한 공지 정보를 채웠습니다. 제출 전 원문과 대조하세요."):""}
    ${data.edges.filter(e=>["ADD","DROP"].includes(e.kind)).map(e=>h`<fieldset>
       <legend>${kind[e.kind]} · ${e.old_id||e.new_id}　links.csv #${e.record}</legend>
       <div class="triple">${field("별도 공지일","date"+e.record,"date",data.prior_notices[e.record]?.published||e.effective)}${field("근거 위치","loc"+e.record,"text",data.prior_notices[e.record]?.locator||"links.csv #"+e.record)}
       ${field("승인 근거 / 사유","why"+e.record,"text",data.prior_notices[e.record]?.reason||"")}</div></fieldset>`)}
    ${field("검토 전용 업무 코드 · 쉼표 구분 (선택)","manual","text",data.manual.join(", "),"제한 예외가 있으면 공개 요약과 정책 확인",false)}
    <label class="field"><span>수정·소실 사유</span><textarea name="reason" rows="2" maxlength="1000" placeholder="권한·시행 범위가 바뀌거나 기존 근거가 사라지면 필수입니다."></textarea></label>
    ${check("verified","원문 위치, 적용 사실, 연결과 공지일, 열람군별 회신 정책을 확인했습니다.")}
    <div class="actions end">${button("reload","취소")}${submit("독립 심사 요청","approve")}</div></form></section>`);
  wire(data);$("preview").scrollIntoView({block:"start"});
}
async function send(form){
  const p=values(form),notices={};
  if(!state.preview||!state.upload)throw new Error("새 원장을 먼저 검증하세요.");
  for(const e of state.preview.edges.filter(e=>["ADD","DROP"].includes(e.kind))){
    notices[e.record]={published:p["date"+e.record],locator:p["loc"+e.record],reason:p["why"+e.record]};
  }
  const r=await api("submit",{files:state.upload,base:state.base,notices,manual:p.manual.split(",").map(v=>v.trim()).filter(Boolean),
       verified:!!p.verified,reason:p.reason},60000);
  await manage();notice(r.status==="IDEMPOTENT"?"이미 처리한 묶음입니다.":"심사를 요청했습니다.");
}
async function request(_,id){
  const which=state.openReview=Symbol();
  const data=await api("detail",{id}),r=data.request,edit=state.profile.role==="editor";
  if(state.openReview!==which||(!$("preview")))return;
  const pending=r.status==="PENDING";
  modal("심사 자료 대조",h`<div class="flow">
    <div class="facts"><strong>${statusName[pending&&data.stale?"STALE":r.status]}</strong><span>${r.author}</span><span>${stamp(r.at)} KST</span></div>
    ${r.reason?box(h`제출 사유　${r.reason}`):""}
    ${sections(data)}
    ${r.memo?box(h`${r.reviewer} · ${r.memo}`):""}
    ${pending&&edit?button("cancel-request","심사 요청 취소","x","",id):""}
    ${pending&&!edit?h`<form id="review" class="flow">
      ${data.stale?box("검토 중 기준판이 변경되어 게시할 수 없습니다. 반려 후 다시 제출하세요.",true):""}
      ${data.backup_due?box("게시 전 운영자가 최신 백업을 대조해야 합니다.",true):""}
      ${r.risk?check("risk","기간 단축·소실·권한 변경의 사유와 영향을 따로 확인했습니다.",false):""}
      ${check("verified","원문과 변경 전후, 연결 근거, 열람군 및 예외의 회신 정책을 대조했습니다.",false)}
      <label class="field"><span>검토 의견</span><textarea name="memo" maxlength="1000" rows="2" placeholder="반려 또는 별도 확인이 있는 경우 필수"></textarea></label>
      <div class="actions end">${button("reject","반려","x")}${submit("게시 승인","approve")}</div></form>`:""}</div>`,"wide");
  wire(data);
}
async function review(form,action="approve"){
  const p=values(form),r=state.detail.request;
  await api("review",{action,id:r.id,digest:r.digest,memo:p.memo,risk:!!p.risk,verified:!!p.verified},60000);
  close();await manage();notice(action==="approve"?"새 승인본을 게시했습니다. 운영자가 권한 명부와 백업을 갱신하세요.":"자료를 반려했습니다.");
}
function inspect(form){
  const key=form.closest("#preview")?"draft-":"";
  const i=values(form).id.trim(),data=key?state.preview:state.detail,r=data.rules.find(v=>v.id===i);
  put(key+"inspection",r?h`<p>clauses.csv #${r.record}</p>${cell(r)}
    ${data.edges.filter(e=>[e.old_id,e.new_id].includes(i)).map(e=>h`<p>links.csv #${e.record}</p>${cell(e)}`)}
    <p>동의어　${data.terms.filter(t=>t.topic===r.topic).map(t=>t.term).join(" · ")||"없음"}</p>`:box("해당 조항을 확인할 수 없습니다."));
}
async function authorize(form,confirm=true){
  const p=values(form);
  await api("authorize",{id:p.id,memo:p.memo,confirm});
  close();await manage();notice("권한 요청을 처리했습니다.");
}
export const manageForms={upload:preview,inspect,"draft-inspect":inspect,send,review,authorize};
export const manageClicks={
  reload:manage,"open-request":request,reject:()=>review($("review"),"reject"),
  "cancel-request":async(_,id)=>{await api("review",{action:"cancel",id});close();await manage();notice("요청을 취소했습니다.")},
  "delta-prev":el=>step(el,-1),"delta-next":el=>step(el,1),
  "access-review":(_,id)=>modal("권한 변경 확인",h`<form id="authorize" class="flow">
    <input name="id" type="hidden" value="${id}">${field("확인 근거 또는 반려 사유","memo")}
    <div class="actions end">${button("reject-access","반려","x")}${submit("권한 변경 승인","shield")}</div></form>`),
  "reject-access":()=>authorize($("authorize"),false)
};
