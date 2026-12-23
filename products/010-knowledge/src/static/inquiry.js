import {$,state,h,icon,button,small,option,list,field,check,box,empty,heading,submit,cancel,tabs,notice,modal,close,
  api,values,put,roles,events,scopes,locationOf,getLabel,stamp,nonce,localDate,protect,report,cancelled} from "./view.js";

const modes=[["LOOKUP","적용 검토"],["COMPARE","개정 비교"],["SOURCE","원문 탐색"]];
const choices={event:events,scope:{HQ:scopes.HQ,BUSAN:scopes.BUSAN}};
const unitNames={KRW:"원",DAY:"일",TIMES:"회",YEAR:"년",EA:"개"};
const scope=r=>getLabel(scopes,r.scope);
const dates=r=>h`<span class="mono">${r.start} – ${r.end||"계속"}</span>`;
const th=(keys)=>h`<thead><tr>${keys.map(k=>h`<th>${k}</th>`)}</tr></thead>`;
const message=hit=>["CONFLICT","REVIEW","INVALID"].includes(hit.status);
const datesOf=p=>p.d1+(p.d2?" → "+p.d2:"");
const tone=hit=>message(hit)?"warn":hit.certainty==="YES"?"ready":"";
const queryTitle = r=>r.doc+" "+r.number;
const defaultConditions = ()=>({mode:"LOOKUP",query:"",event:"",scope:"",d1:"",d2:"",known:localDate(),field:"text",doc:""});
function codeSelector(label,name,value){
  const other=value&&!Object.hasOwn(choices[name],value);
  return h`<label class="field"><span>${label}</span>
    <select name="${name}" required>${option("","선택하세요",!value)}${list(choices[name],value)}${option("*","직접 입력",other)}</select>
    <input aria-label="${label} 코드" name="${name}Code" value="${other?value:""}" autocomplete="off" placeholder="사내 코드" ${!other?"hidden":""}></label>`;
}
function read(){
  const p=values($("query"));
  p.mode=state.mode;
  for(const name of ["event","scope"]){
    if(p[name]==="*")p[name]=p[name+"Code"];
    delete p[name+"Code"];
  }
  return p;
}
export function inquiry(initial={}) {
  const p={...defaultConditions(),...initial};
  state.mode=p.mode;state.request++;state.result=state.record=null;state.selected=0;
  put("main",h`<section class="inquiry">
    <div class="page-line"><h1>문의 검토</h1>${tabs(modes,p.mode,"검토 방식")}</div>
    <form id="query" autocomplete="off" novalidate>
      <div class="criteria ${p.mode==="COMPARE"?"comp":""}">
        ${codeSelector("기준 사건","event",p.event)}
        ${field(p.mode==="COMPARE"?"과거 적용일":"사건 적용일","d1","date",p.d1)}
        ${p.mode==="COMPARE"?h`<div class="exchange">${small("swap","날짜 교환","swap")}</div>${field("이후 적용일","d2","date",p.d2)}`:""}
        ${codeSelector("대상 사업장","scope",p.scope)}
        ${field("자료 기준일 · KST","known","date",p.known)}
      </div>
      <div class="searchline">
        ${p.mode==="SOURCE"?h`<select name="field" aria-label="원문 검색 기준">${list({text:"제목·본문",number:"번호 일치",id:"ID 일치"},p.field)}</select>
          <input name="doc" aria-label="규정명 일치" placeholder="규정명 (선택)" value="${p.doc}">`:""}
        <div class="query-input">${icon("search",18)}<input aria-label="검색어" name="query" value="${p.query}" placeholder="${p.mode==="SOURCE"?"제목·본문 또는 정확한 번호와 ID":"업무명 또는 찾을 문구를 입력하세요"}" maxlength="512" autocomplete="off" spellcheck="false">
          ${small("clear","검색어 지우기","x")}
          <div id="suggestions" class="suggestions" role="group" aria-label="승인 용어"></div>
        </div>
        ${submit(p.mode==="COMPARE"?"개정 비교":p.mode==="SOURCE"?"원문 찾기":"근거 찾기","search")}
        ${small("reset","조건 초기화","refresh")}
      </div>
    </form></section>
    <div id="error" role="alert"></div><div id="result" aria-live="polite"></div>`);
  instructions();
  const f=$("query");
  f.addEventListener("input",evt=> {
    const name=evt.target.name;
    if(name==="event"||name==="scope"){
      const input=f.elements[name+"Code"];input.hidden=evt.target.value!=="*";if(!input.hidden)input.focus();
    }
    invalidate();
    if(name==="query")schedule();
  });
  f.elements.query.addEventListener("focus",schedule);
  f.addEventListener("focusout",()=>setTimeout(()=>{if(!document.activeElement?.closest(".query-input"))put("suggestions","")},100));
}
function instructions(){
  put("result",h`<div class="guide">
    <div class="guide-label">${icon("book",21)}<strong>${state.mode==="COMPARE"?"두 날짜의 원문과 연결을 대조합니다.":state.mode==="SOURCE"?"열람 가능한 조항에서 직접 찾습니다.":"신청일과 실제 사건일을 구분하세요."}</strong></div>
    <div class="guide-grid">
      <section><small>01</small><b>기준 사건과 적용일</b><p>예를 들어 출장 정산은 문의가 들어온 날과 출장이 끝난 날이 다를 수 있습니다.</p></section>
      <section><small>02</small><b>대상과 자료 기준일</b><p>해당 사업장과 공통 규정을 함께 봅니다. 기준일까지 공지된 자료만 표시합니다.</p></section>
      <section><small>03</small><b>회신 전 근거 확인</b><p>시행일은 포함하고 종료일은 제외합니다. 상충하거나 해석이 필요하면 검토 메모로 넘깁니다.</p></section>
    </div></div>`);
}
function invalidate() {
  state.request++;clearTimeout(state.hint);
  state.result=state.record=null;state.selected=0;
  put("suggestions","");put("error","");put("result","");
}
function schedule(){
  if(!$("query")||state.mode==="SOURCE")return;
  const p=read(),n=state.request;
  if(!p.event||!p.scope||!p.d1||!p.known)return;
  clearTimeout(state.hint);
  state.hint=setTimeout(async()=>{
    if(n!==state.request||!$("query"))return;
    try{
      const data=await api("suggest",p);
      if(n!==state.request||!document.activeElement?.closest(".query-input"))return;
      put("suggestions",data.terms.map(t=>button("term",t,"search","",t)));
    }catch(err){if(err!==cancelled&&n===state.request)put("suggestions","")}
  },180);
}
async function lookup(){
  const p=read();invalidate();const n=state.request;
  put("result",h`<div class="loading">승인 근거를 확인하고 있습니다.</div>`);
  try{
    const hit=await api("search",p);
    if(n!==state.request||!$("query"))return;
    state.result=hit;draw(hit);
  }catch(err){if(n===state.request){put("result","");throw err}}
}
function overview(hit){
  const a=hit.before,b=hit.after,p=hit.conditions;
  if(!p||!a?.length)return null;
  const comparison=p.mode==="COMPARE";
  const single=a.length===1&&b.length===1;
  const conflict=hit.status==="CONFLICT";
  const fork=a.length===1&&b.length===2&&hit.links?.filter(l=>l.kind==="SPLIT"&&l.old_id===a[0].id).length===2;
  if(!conflict&&!fork&&(hit.certainty!=="YES"||!(comparison?single:a.length===1)))return null;
  const group=conflict?a:fork?b:a.concat(b);
  if(!group.length||group.length>2||group.some(x=>!x.unit||!x.value||!/^[-]?\d{1,12}$/.test(x.value)))return null;
  const same=single&&a[0].fact===b[0].fact&&a[0].unit===b[0].unit;
  const pair=comparison&&single&&same&&hit.certainty==="YES";
  if(comparison&&!pair&&!fork)return null;
  
  
  const label=conflict?h`${a[0].title} · 적용 우선순위 확인 필요`:fork?h`${queryTitle(a[0])}에서 두 조항으로 분할`:pair?h`${a[0].title} · ${sourceFact(a[0])} → ${sourceFact(b[0])}`:h`${a[0].title} · ${sourceFact(a[0])}`;
  const excerptLabel=r=>{
    const terms=["취소","신청","통보","정산","반납","보고","등록","해지"].filter(term=>r.text.includes(term));
    return terms.length===1?"“"+terms[0]+"”":r.fact;
  };
  const shortQuote=r=>r.text.length<=62&&!/[\r\n]/.test(r.text);
  const subtitle=pair?h`${shortQuote(b[0])?b[0].text:queryTitle(a[0])+" → "+queryTitle(b[0])}`:fork?h`분할된 조항별 적용 조건을 원문에서 확인하세요.`:!conflict&&shortQuote(a[0])?a[0].text:hit.reason;
  const chart=pair&&group.every(x=>x.unit==="DAY"&&Number(x.value)>0&&Number(x.value)<=31);
  const max=chart?Math.max(...group.map(x=>Number(x.value))):0;
  return h`<div class="insight"><div><h2>${label}</h2><p>${subtitle}</p></div>
    <div class="numbers">${group.map((x,i)=>h`<div class="datum"><small>${conflict?scope(x)+" · "+x.number:fork?x.number+" · "+(excerptLabel(x)):((i?p.d2:p.d1)+" · "+x.number)}</small>${sourceFact(x)}
    ${chart?h`<div class="ticks" aria-hidden="true">${Array.from({length:max},(_,j)=>h`<i class="${j<Number(x.value)?"filled":""}"></i>`)}</div>`:""}</div>`)}</div></div>`;
}
function summary(hit,actions=""){
  const detail=overview(hit);
  if(detail)return h`<section class="decision focus-result ${tone(hit)}"><div class="decision-label">${icon(message(hit)?"warning":"done",18)}<strong>${hit.label}</strong>${hit.match?h`<span class="marker">${hit.match}</span>`:""}</div>
    ${detail}<div class="review-bar"><span>${icon(message(hit)?"lock":"file",16)} ${message(hit)?"확정 보류 · 소관 부서 확인 필요":state.record?"저장 시점 원문 · 읽기 전용":hit.conditions.mode==="COMPARE"?h`${getLabel(events,hit.conditions.event)} 기준　·　${hit.reason}`:"해당 시점에 적용되는 승인 원문"}</span><div class="actions">${actions}</div></div></section>`;

  return h`<div class="decision ${tone(hit)}"><div class="decision-body">
    <div class="decision-label">${icon(message(hit)?"warning":hit.certainty==="YES"?"done":"info",19)}
      <h2>${hit.label}</h2>${hit.match?h`<span class="marker">${hit.match}</span>`:""}</div>
    <p>${hit.reason}</p></div><div class="actions">${actions}</div></div>`;
}
function conditionLine(hit){
  const p=hit.conditions;
  return h`<div class="facts"><b>${p.query}</b><span>${getLabel(events,p.event)}</span><span>${datesOf(p)}</span>
  <span>${getLabel(scopes,p.scope)}</span><span>자료 기준 ${p.known} KST</span><span>승인본 ${hit.approval.number}</span></div>`;
}
function actions(hit,saved=false){
  const note=hit.certainty!=="YES";
  return [
    !saved&&hit.status!=="SOURCE"&&hit.proof?button("save-dialog",note?"검토 메모 남기기":"근거 기록 저장","save","primary"):"",
    !note?button("copy-dialog","인용 복사","copy"):""
  ];
}
function draw(hit, saved=false){
  const rows=hit.before.concat(hit.after);
  if(!rows.length){
    put("result",h`${summary(hit)}${empty("일자·대상·검색어를 확인하세요.","표시되는 근거가 없어도 규정의 존재 여부를 판단할 수 없습니다.","search")}`);
    return;
  }
  const compare=hit.conditions.mode==="COMPARE";
  put("result",h`${saved?conditionLine(hit):""}${summary(hit,actions(hit,saved))}
    ${compare?comparePanel(hit):h`<div class="split ${hit.status==="CONFLICT"?"clash":rows.length===1?"singular":""}"><section class="list-panel">
      <div class="panel-title"><h3>적용 원문 <span class="count">${rows.length}</span></h3>
        <span>종료일 미포함</span></div><div class="table-wrap"><table class="results">
      ${th(["상태","규정·조 번호","제목","시행 구간","대상","담당"])}
      <tbody>${rows.map((r,i)=>h`<tr data-row="${i}" class="${state.selected===i?"selected":""}">
      <td><span class="row-state">${icon(message(hit)?"warning":"file",14)}${hit.status==="CONFLICT"?"상충":message(hit)?"검토":hit.status==="SOURCE"?"원문":"적용"}</span></td>
      <td><button class="row-link" type="button" data-act="select" data-id="${i}" aria-pressed="${String(i===state.selected)}">${r.doc}<br>${r.number}</button></td>
      <td>${r.title}${hit.before.length>1?h`<br>${sourceFact(r)}`:""}</td><td class="period mono">${r.start}<br><span>– ${r.end||"계속"}</span></td><td>${scope(r)}</td><td>${r.owner}</td></tr>`)}</tbody></table></div>
      <div class="list-foot">${icon("shield",14)} 현재 열람 범위 · 승인본 ${hit.approval.number} <span>${stamp(hit.approval.at)}</span></div>
    </section><aside id="detail" aria-label="선택한 원문"></aside></div>`}
    ${hit.certainty==="NO"&&hit.status!=="SOURCE"?h`<p class="footnote">이 상태에서는 확정 회신이 제한됩니다. 상충·예외는 소관 부서에서 확인하세요.</p>`:""}`);
  if(!compare)selectRow(state.selected,saved);
}
function sourceFact(r){
  const unit=getLabel(unitNames,r.unit);
  return r.value&&/^-?\d+$/.test(r.value)?h`<b class="metric">${r.value.replace(/\B(?=(\d{3})+(?!\d))/g,",")}${unit}</b>`:"";
}
function trace(r,approval){
  return h`<dl class="trace">
    <dt>원본 위치</dt><dd>${locationOf(r)}</dd>
    <dt>시행 구간</dt><dd>${dates(r)} <span class="muted">종료일 제외</span></dd>
    <dt>공지일</dt><dd>${r.published} · ${scope(r)}</dd>
    <dt>소관 부서</dt><dd>${r.owner}</dd>
    <dt>판본 / ID</dt><dd>${r.version} / ${r.id}</dd>
    <dt>승인 이력</dt><dd>${approval.author} → ${approval.reviewer} · ${stamp(approval.at)}</dd>
    <dt>비교 항목</dt><dd>${r.fact} · ${r.value||"검토"} ${r.unit}</dd></dl>`;
}
function selectRow(index,saved=false){
  const hit=state.result,r=hit?.before[index];if(!r||!$("detail"))return;
  state.selected=index;
  for(const row of document.querySelectorAll("[data-row]")){
    const active=Number(row.dataset.row)===index;
    row.classList.toggle("selected",active);row.querySelector("button").setAttribute("aria-pressed",String(active));
  }
  if(hit.status==="CONFLICT"){
    put("detail",h`<div class="panel-title"><h3>상충 원문 전체</h3><span>우선순위 미지정</span></div>
      <div class="conflicting">${hit.before.map((item,i)=>h`<article data-active="${String(i===index)}">
        <div class="between"><h3>${queryTitle(item)} · ${scope(item)}</h3>${sourceFact(item)}</div>
        <p>${item.text}</p><small>${item.owner} · ${item.version}판 · ${locationOf(item)}</small>
        <details><summary>적용 구간과 승인 이력</summary>${trace(item,hit.approval)}</details>
      </article>`)}</div>`);return;
  }
  const proposal=r.end&&r.end<=localDate()&&r.end<=hit.conditions.known&&r.end>hit.conditions.d1?r.end:"";
  put("detail",h`<div class="panel-title"><h3>원문 상세</h3>${!saved?button("history","연혁","clock","flat"):""}</div>
    <div class="detail-body">
      <div class="between"><h2>${queryTitle(r)} <span class="muted">· ${r.title}</span></h2>${sourceFact(r)}</div>
      <blockquote>${r.text}</blockquote>
      ${trace(r,hit.approval)}
      ${!saved?h`<div class="actions">${button("compare-date",proposal?proposal.slice(5).replace("-","월 ")+"일과 비교":"다른 날짜와 비교","diff","",proposal)}
      ${hit.status==="SOURCE"?button("to-lookup","적용 검토","arrow","flat"):""}</div>`:""}</div>`);
}
function marked(part,key,idx,raw){
  const chunks=part?.diff?.[key]?.[idx];
  return chunks?chunks.map(([v,on])=>on?(idx?h`<ins>${v}</ins>`:h`<strong class="previous-value">${v}</strong>`):v):raw;
}
function comparePanel(hit){
  const side=(rows,date,index)=>h`<section class="edition"><div class="panel-title">
      <h3>${index?"이후":"과거"} <span class="mono">${date}</span></h3>
      <span>${index?"이후 시점 원문":"이전 시점 원문"}</span></div>
    ${rows.length?rows.map(r=>{
      const part=hit.parts.find(p=>p[index?"after":"before"]===r.id);
      const changes=Object.keys(part?.diff||{}).filter(k=>!["title","text"].includes(k));
      return h`<article>
        <div class="between"><h2>${r.doc} ${r.number} <span class="muted">· ${marked(part,"title",index,r.title)}</span></h2>${sourceFact(r)}</div>
        <div class="subline"><span>${r.version}판</span><span>${scope(r)}</span><span>${dates(r)}</span></div>
        <p class="source">${locationOf(r)} · ${r.owner}</p><blockquote>${marked(part,"text",index,r.text)}</blockquote>
        ${part&&hit.parts.length>1?h`<strong>${part.label}</strong>`:""}
        ${changes.length?h`<div class="subline">${changes.map(k=>h`<span>${getLabel({event:"사건",scope:"대상",unit:"단위",fact:"항목",value:"값"},k)}　${marked(part,k,index,r[k])}</span>`)}</div>`:""}
        <details><summary>원본과 승인 이력</summary>${trace(r,hit.approval)}</details></article>`;
    }):empty(index?"명시적 폐지":"도입 전","승인된 연결 근거는 아래에서 확인하세요.","diff")}
  </section>`;
  return h`<div class="compare-grid ${hit.before.length===1&&hit.after.length===2&&hit.links?.some(l=>l.kind==="SPLIT")?"branching":""}">${side(hit.before,hit.conditions.d1,0)}${side(hit.after,hit.conditions.d2,1)}</div>
    <div class="link-box"><b>${icon("diff")} 개정 근거</b>
    ${hit.links.length?hit.links.map(e=>h`<div class="link-item"><span>${e.old_id||"신설"} → ${e.new_id||"폐지"}</span>
      <span>${getLabel({SAME:"승계",SPLIT:"분할",MERGE:"통합",ADD:"신설",DROP:"폐지"},e.kind)} · ${e.review==="CONFIRMED"?"승인":"검토 대기"}</span>
      <span>시행 ${e.effective}</span><span>공지 ${e.published}</span><span>${e.file} #${e.record}</span>
      ${e.notice?h`<span>${e.notice.locator} · ${e.notice.reason}</span>`:""}</div>`)
      :h`<span>${hit.status==="UNCHANGED"?"동일한 원문 ID":"승인된 전체 승계 관계를 확인하세요."}</span>`}
    <span class="muted">종료일 미포함</span></div>
    ${hit.reuse?.length?h`<section class="reuse"><h3>이전 번호의 별도 신설 항목</h3>
    ${hit.reuse.map(({row:r,edge:e})=>h`<p>${queryTitle(r)} · ${r.title} · ${r.start} 시행 · ${locationOf(r)} · ${e.file} #${e.record}</p>`)}
    <small>다른 계보입니다. 이 문의의 인용 범위에서 제외합니다.</small></section>`:""}`;
}

function compact(hit){
  return h`${conditionLine(hit)}${hit.before.concat(hit.after).map(r=>h`<div class="citation">
    <strong>${queryTitle(r)} · ${r.title}</strong><p>${r.text}</p><small>${r.version}판 · ${r.owner} · ${locationOf(r)}</small>
  </div>`)}`;
}
async function saveDialog(){
  const hit=state.result;
  if(!hit?.proof)return;
  const data=await api("members");
  if(hit!==state.result)return;
  const note=hit.certainty!=="YES";
  state.ticket=nonce();
  modal(note?"검토 메모 남기기":"근거 기록 저장",h`<form id="save-form" class="flow">
    ${compact(hit)}
    ${note?box("확정 회신을 보낼 수 없습니다. 내부 검토 사유를 남겨 주세요.",true):""}
    <label class="field"><span>수신자</span><select name="recipient">${option("","나만 열람")}${data.recipients.map(i=>option(i,i))}</select></label>
    <label class="field"><span>${note?"검토 사유":"인계 메모 (선택)"}</span><textarea name="memo" rows="2" maxlength="1200" placeholder="개인정보나 다른 열람 범위의 내용은 넣지 마세요." ${note?"required":""}></textarea></label>
    ${check("checked","전체 근거의 원문·판본·담당과 수신 범위를 확인했습니다.")}
    <div class="actions end">${cancel()}${submit(note?"메모 저장":"기록 저장","save")}</div></form>`);
}
async function save(form){
  const hit=state.result;
  if(!hit?.proof)return;
  const data=values(form);
  const response=await api("save",{ticket:state.ticket,kind:hit.certainty==="YES"?"CITATION":"NOTE",
    checked:!!data.checked,memo:data.memo,recipient:data.recipient,conditions:hit.conditions,proof:hit.proof});
  if(!form.isConnected||hit!==state.result)return;
  modal("기록을 저장했습니다",h`<p>작성자와 지정 수신자가 현재 권한으로 다시 열 수 있습니다.</p>
   <div class="code-strip"><code id="reference">${response.record.id}</code>${small("copy-ref","기록 ID 복사","copy")}</div>
   <div class="actions end">${button("close","닫기")}${button("open-record","기록 열기","arrow","primary",response.record.id)}</div>`);
}
function copyDialog(){
  const hit=state.result;
  if(hit?.certainty!=="YES")return;
  modal("인용 범위 확인",h`<form id="copy-form" class="flow">${compact(hit)}
    ${box("클립보드에 복사한 문구는 권한을 회수해도 지워지지 않습니다. 필요한 범위에서만 사용하세요.",true)}
    ${check("consent","인계 대상과 사내 보안 규정을 확인했습니다.")}
    <div class="actions end">${cancel()}${submit("확인 후 복사","copy")}</div></form>`);
}
async function copy(form){
  const hit=state.result, payload=state.record?{id:state.record.id}:{proof:hit.proof,conditions:hit.conditions};
  const result=await api("citation",{...payload,consent:!!values(form).consent});
  if(!form.isConnected||hit!==state.result)return;
  await navigator.clipboard.writeText(result.plain);
  if(form.isConnected){close();notice("승인 원문과 위치를 복사했습니다.")}
}
export async function archive(reference=""){
  state.request++;state.record=state.result=null;
  put("main",h`${heading("검토 기록","내가 작성했거나 수신자로 지정된 기록입니다. 권한은 열 때마다 확인합니다.")}
    <form id="find-record" class="inline-search"><input name="ref" aria-label="기록 ID" placeholder="기록 ID 24자리" autocomplete="off" maxlength="64" required>${submit("기록 열기","folder")}</form>
    <div id="error" role="alert"></div><div id="result"></div>`);
  if(reference){await openRecord(reference);return}
  const n=state.request;
  const data=await api("records");
  if(n!==state.request)return;
  put("result",data.items.length?h`<div class="table-wrap border"><table>${th(["판정","문의","적용일","작성자","수신자","저장 일시","열기"])}
    <tbody>${data.items.map(row=>h`<tr><td>${row.label}</td><td>${row.query}</td><td>${row.date}</td>
    <td>${row.author}</td><td>${row.recipient}</td><td>${stamp(row.at)}</td><td>${button("open-record","열기","folder","flat",row.id)}</td></tr>`)}</tbody></table></div>`:
    empty("열 수 있는 기록이 없습니다.","문의 검토에서 적용 근거 또는 검토 메모를 저장하세요."));
}
async function openRecord(id){
  close();invalidate();
  const n=state.request;
  const data=await api("reopen",{id});
  if(n!==state.request)return;
  const r=data.record;
  state.result=r.result;state.record=r;
  put("main",h`<div class="page-line"><h1>${r.kind==="NOTE"?"검토 메모":"회신 근거"} <span class="marker">읽기 전용</span></h1>
    <div class="actions">${button("records","목록","record")}${button("recheck","현재 기준 재조회","refresh")}</div></div>
    <div class="between record-meta"><div class="facts"><strong>${r.author} → ${r.recipient}</strong> ${stamp(r.at)} KST</div>
    <div class="code-strip"><code id="reference">${r.id}</code>${small("copy-ref","기록 ID 복사","copy")}</div></div>
    ${r.memo?h`<div class="memo">${r.memo}</div>`:""}<div id="error" role="alert"></div><div id="result"></div>`);
  draw(r.result,true);
}
async function recheck(){
  const initial=state.result;
  const hit=await api("search",{...initial.conditions,known:localDate()});
  if(state.result!==initial)return;
  const contents=(title,verdict)=>h`<section><h3>${title}</h3>${summary(verdict)}${verdict.conditions?compact(verdict):""}</section>`;
  modal("최초 기록과 현재 승인본",h`<div class="dual">${contents("저장 당시",initial)}${contents("오늘 기준",hit)}</div>
  <div class="actions end">${button("close","닫기")}${button("new-query","별도 문의로 열기","arrow","primary")}</div>`,"wide");
}
async function history(){
  const hit=state.result,r=hit.before[state.selected];
  const data=await api("original",{id:r.id,known:hit.conditions.known});
  if(hit!==state.result||hit.before[state.selected]!==r)return;
  modal("열람 가능한 개정 연혁",h`<p>자료 기준 ${hit.conditions.known} · 같은 계보 · 종료일 제외</p>
    ${data.history?.slice().reverse().map(v=>h`<div class="citation"><b>${v.doc} ${v.version}판　${v.number} · ${v.title}</b>
    <p>${v.text}</p><small>${dates(v)} · ${locationOf(v)} · ${scope(v)}</small></div>`)}`);
}
export const inquiryForms={
  query:lookup, "save-form":save, "copy-form":copy, "find-record":form=>openRecord(values(form).ref.trim())
};
export const inquiryClicks={
  tab:(_,id)=>{const p=read();inquiry({...p,mode:id,d2:id==="COMPARE"?p.d2:"",doc:"",field:"text"})},
  reset:()=>inquiry({mode:state.mode}),
  swap:()=>{const p=read();inquiry({...p,d1:p.d2,d2:p.d1})},
  clear:()=>{const target=$("query").elements.query;target.value="";invalidate();target.focus()},
  term:(_,id)=>{$("query").elements.query.value=id;invalidate();return lookup()},
  select:(_,id)=>selectRow(Number(id),!!state.record),
  "compare-date":(_,id)=>{const p=read();inquiry({...p,query:state.result.status==="SOURCE"?state.result.before[state.selected].title:p.query,mode:"COMPARE",d2:id,field:"text",doc:""});
    if(id)return lookup();$("query").elements.d2.focus()},
  "to-lookup":()=>{const p=read();inquiry({...p,mode:"LOOKUP",query:state.result.before[state.selected].title,field:"text",doc:""})},
  history, "save-dialog":saveDialog, "copy-dialog":copyDialog, recheck,
  "copy-ref":async()=>{const n=state.version;await navigator.clipboard.writeText($("reference").textContent);if(n===state.version)notice("기록 ID를 복사했습니다.")},
  "open-record":(_,id)=>{if(state.page==="records")return openRecord(id);
    document.dispatchEvent(new CustomEvent("navigate",{detail:{page:"records",id}}))},
  "new-query":()=>document.dispatchEvent(new CustomEvent("navigate",{detail:{page:"inquiry",initial:{...state.result.conditions,known:localDate()}}}))
};
document.addEventListener("keydown",e=>{
  if($("modal").open)return;
  if(e.key==="Escape"){
    if($("suggestions")?.children.length){$("query").elements.query.focus();clearTimeout(state.hint);put("suggestions","")}
    else if(state.record)protect(null,()=>archive());
    else if(state.result&&$("query")){invalidate();$("query").elements.query.focus()}
    return;
  }
  if(!["ArrowDown","ArrowUp"].includes(e.key))return;
  const inRow=e.target.matches(".row-link"), inQuery=e.target.closest(".query-input");
  if(!inRow&&!inQuery)return;
  let nodes=Array.from(document.querySelectorAll(inRow?".row-link":"#suggestions button"));
  if(!nodes.length&&inQuery)nodes=Array.from(document.querySelectorAll(".row-link"));
  if(!nodes.length)return;
  e.preventDefault();
  const pos=nodes.indexOf(e.target), n=pos<0?0:Math.min(nodes.length-1,Math.max(0,pos+(e.key==="ArrowDown"?1:-1)));
  nodes[n].focus();if(nodes[n].classList.contains("row-link"))nodes[n].click();
});
