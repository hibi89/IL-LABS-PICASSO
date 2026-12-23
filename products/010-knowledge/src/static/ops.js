import {$,state,h,icon,button,small,option,list,field,check,box,empty,heading,submit,cancel,notice,modal,close,
  api,values,put,roles,stamp,logoutLocal,fileBody,download,brand,report} from "./view.js";

const rolesOrder=["reader","reader","editor","approver","operator"];
const operations={
  SETUP:"최초 설정",LOGIN:"로그인",LOGIN_FAILED:"로그인 실패",LOGOUT:"로그아웃",SUBMIT:"원장 심사 요청",
  APPROVED:"게시 승인",CANCELLED:"요청 취소",REJECTED:"반려",RECORD:"검토 기록 저장",REOPEN:"기록 재열기",
  ACCESS_REVOKED:"열람 회수",ACCESS_REQUEST:"열람 확대 요청",ACCESS_APPLIED:"열람 확대 확인",ACCESS_REJECTED:"권한 요청 반려",
  PASSWORD:"암호 교체",TERMINATE:"세션 종료",MEDIA_BACKUP:"백업 생성",MEDIA_ROSTER:"명부 생성",
  VERIFIED_BACKUP:"백업 매체 검증",VERIFIED_ROSTER:"명부 매체 검증",COPY:"인용 복사",
  RESTORE_LOCKED:"복원 후 열람 차단",ROSTER_VERIFIED:"최신 권한 대조"
};
const upload=(label,name,accept)=>h`<label class="field"><span>${label}</span><input type="file" name="${name}" accept="${accept}" required></label>`;
const keyField=()=>field("분리 보관한 복구키","key","password","","64자리");
const intro=(title,body)=>h`<main class="entry"><section class="setup-card">
  <div class="between">${brand()}${small("theme","화면 테마 바꾸기","sun")}</div>
  <h1>${title}</h1>${body}<div id="error" role="alert"></div></section></main>`;
export function setup(){
  put("app",intro("첫 사용 설정",h`<p>한 조직에서 5명이 교대 사용합니다. 열람군 이름은 원장의 acl 코드와 맞춰 주세요.</p>
    <form class="flow" id="setup" autocomplete="off">
    <div class="dual">${field("조직명","name","text","","사내 표시 이름")}${field("등록 열람군 · 쉼표 구분","groups","text","ALL, FIN, HR")}</div>
    <section class="user-grid">
      <strong>역할</strong><strong>개인 ID</strong><strong>열람군</strong><strong>개인별 암호 · 12자 이상</strong>
      ${rolesOrder.map((r,i)=>h`<span>${roles[r]}</span><input aria-label="${roles[r]} ${i+1} ID" name="uid${i}" maxlength="40" autocomplete="off" required>
       <input aria-label="${roles[r]} ${i+1} 열람군" name="groups${i}" value="${["ALL","ALL, FIN","ALL, FIN, HR","ALL, FIN, HR",""][i]}" ${i===4?"disabled":"required"}>
       <input type="password" aria-label="${roles[r]} ${i+1} 암호" name="pw${i}" minlength="12" maxlength="128" autocomplete="new-password" required>`)}
    </section>
    ${box("작성자와 승인자는 서로 다른 사람이어야 합니다. 운영자는 원문을 볼 수 없습니다. 전체 묶음 게시에는 작성자와 승인자 모두 원장의 모든 열람군이 필요합니다. 설정 후 개인별로 암호를 교체하세요.")}
    ${check("ready","개인 계정과 담당 범위를 확인했고 별도 복구키를 보관할 준비가 되었습니다.")}
    <div class="between">${button("fresh-restore","기존 백업에서 복원","clock","flat")}${submit("조직 만들기","arrow")}</div></form>`));
}
async function create(form){
  const p=values(form),groups=s=>s.split(",").map(v=>v.trim()).filter(Boolean);
  const res=await api("setup",{name:p.name,groups:groups(p.groups),users:rolesOrder.map((role,i)=>({
    role,id:p["uid"+i],groups:groups(p["groups"+i]||""),password:p["pw"+i]}))});
  put("app",intro("복구 정보를 따로 보관하세요",h`
    ${box("복구키는 지금 한 번만 표시됩니다. 키를 잃으면 백업을 사용할 수 없습니다. 백업 매체와 다른 안전한 곳에 적어 두세요.",true)}
    <dl class="secret"><dt>조직 식별번호</dt><dd id="org-id">${res.org}</dd>
      <dt>복구키 · 64자리</dt><dd id="recovery-key">${res.key}</dd></dl>
    <form id="confirm-setup" class="flow">${field("보관한 키의 마지막 8자리","suffix","password")}
    ${check("ready","조직 번호와 키를 다른 곳에 기록했습니다. 지금부터 암호 입력은 각자 진행합니다.")}
    <div class="actions end">${submit("로그인으로 이동","arrow")}</div></form>`));
}
function confirmSetup(form){
  if(values(form).suffix!==$("recovery-key").textContent.slice(-8))throw new Error("키의 뒷자리를 확인하세요.");
  logoutLocal("개인 계정으로 로그인하세요.");
}
export function recovery(){
  put("app",intro("복원 후 열람 잠금",h`<p>백업 이후의 권한 회수를 반영하려면 최신 명부가 필요합니다. 기존 세션은 만료되었습니다.</p>
    <form id="unlock" class="flow" autocomplete="off">
    ${upload("별도 매체에 있는 최신 권한 명부","file",".rrl")}
    ${field("독립 대장에 기록한 최신 명부 번호","access_id")}${keyField()}
    <div class="dual">${field("운영자 ID","id")}${field("현재 운영자 암호","password","password")}</div>
    ${check("confirm","복구 대상 조직과 최신 명부 번호, 철회 계정과 문서 제한 내역을 독립 대장과 대조했습니다.")}
    ${box("다른 장비에서는 이 프로그램이 더 최근 명부의 존재를 알 수 없습니다. 최신 여부를 증명할 수 없으면 열지 마세요.",true)}
    <div class="actions end">${submit("권한 대조 후 잠금 해제","shield")}</div></form>`));
}
const restoreForm=()=>h`<form id="restore" class="flow">
  ${upload("검증한 암호화 백업","backup",".rbl")}${field("복구 대상 조직 식별번호","org")}${keyField()}
  ${box("복원은 백업 시점의 자료로 교체합니다. 현재 운영 중인 조직은 오늘의 백업과 최신 명부를 별도 보존하세요.",true)}
  <div id="restore-summary"></div><div class="actions end">${cancel()}${submit("사본 검사","shield")}</div>
</form>`;
const actionLabel=x=>({backup:"업무 백업",roster:"권한 명부"})[x];
function statistics(v){
  return h`<div class="stats">${Object.entries({editions:"승인본",rows:"현재 원문",versions:"발행판",lineages:"계보",records:"회신·메모",events:"감사 사건"}).map(
    ([k,vv])=>h`<div><small>${vv}</small><b>${v[k]}</b></div>`)}</div>`;
}
async function restore(form){
  const input=form.elements,p=values(form),file=await fileBody(input.backup.files[0]);
  const options={key:p.key,org:p.org,file};
  if(state.pendingRestore&&form.querySelector("[name=confirm]")){
    const r=state.pendingRestore;
    const data=await api("restore",{...options,apply:true,confirm:!!p.confirm,hash:r.hash,revision:r.current?.revision},90000);
    if(data.status==="LOCKED"){close();logoutLocal("");recovery()}
    return;
  }
  const data=await api("restore",options,90000);
  if(!form.isConnected)return;
  state.pendingRestore=data;
  put("restore-summary",h`<h3>백업 시점　${stamp(data.at)} KST</h3>${statistics(data.stats)}
    ${data.current?h`<p>교체할 현재 자료　승인본 ${data.current.editions}개 · 기록 ${data.current.records}개</p>`:""}
    ${data.older?box("24시간을 초과했거나 시스템 시각이 다릅니다. 자료 손실 가능성을 확인하세요.",true):""}
    ${check("confirm","현재 자료를 별도 보존했고 이 사본으로 교체한 뒤 최신 권한 명부를 대조하겠습니다.")}`);
  put(form.querySelector('[type="submit"]'),h`${icon("lock")} 복원하고 열람 잠금`);
}
async function unlock(form){
  const p=values(form);
  const r=await api("unlock",{...p,file:await fileBody(form.elements.file.files[0]),confirm:!!p.confirm},90000);
  if(r.status==="READY")logoutLocal("권한 대조 완료 · 기록 "+r.stats.records+"개를 확인했습니다.");
}
function mediaDialog(kind){
  const action=actionLabel(kind);
  modal(action+" 생성 및 재확인",h`<form id="export-media" class="flow">
   <input type="hidden" name="kind" value="${kind}">
   <p>${kind==="backup"?"개정 승인 전과 업무일 종료 시 원문·승인 이력·검토 기록 전체를 백업합니다.":"사용자·권한·암호·조항 공개 범위가 바뀔 때마다 명부를 갱신합니다."}</p>
   ${keyField()}
   ${box("암호화한 파일은 브라우저 다운로드 폴더에 저장됩니다. 별도 보호 매체로 옮기고 그곳에서 다시 선택하세요.")}
   <div class="actions end">${cancel()}${submit(action+" 저장","download")}</div></form>`);
}
async function createMedia(form){
  const {kind,key}=values(form);
  const r=await api("create_media",{key,kind},90000);
  if(!form.isConnected)return;
  download(r.file,"RuleLens-"+r.at.slice(0,10)+"-"+r.id.slice(0,8)+(kind==="backup"?".rbl":".rrl"));
  modal(actionLabel(kind)+" 매체 확인",h`<form id="verify-media" class="flow"><input type="hidden" name="kind" value="${kind}">
    <p>다른 매체에 보관한 사본을 선택합니다. 재확인 전에는 보존 완료로 기록되지 않습니다.</p>
    <code class="digest">SHA-256　${r.hash}</code>
    ${upload("매체에 옮긴 "+actionLabel(kind),"file",kind==="backup"?".rbl":".rrl")}${keyField()}
    ${check("confirm","파일을 키와 분리한 보호 매체에 보존했습니다.")}
    <div class="actions end">${cancel()}${submit("다시 읽고 대조","shield")}</div></form>`);
}
async function verifyMedia(form){
  const {kind,key}=values(form);
  const r=await api("verify_media",{kind,key,file:await fileBody(form.elements.file.files[0])},90000);
  if(!form.isConnected)return;
  await admin();
  modal(actionLabel(kind)+" 대조 완료",h`<div class="flow">
   ${kind==="roster"?h`<p>독립 대장에 현재 명부 번호를 기록하세요. 과거 번호로 복원하면 회수한 권한이 되살아날 수 있습니다.</p>
   <strong>제${r.stats.epoch}차 명부</strong><code id="media-number" class="digest">${r.stats.access_id}</code>`:statistics(r.stats)}
   <code class="digest">SHA-256　${r.hash}</code><div class="actions end">${button("close","닫기","check","primary")}</div></div>`);
}
function changeAccess(_,id){
  const a=state.admin,user=a.users.find(v=>v.id===id);
  modal("접근 범위 변경",h`<form class="flow" id="access">
    <input name="target" value="${id}" type="hidden">
    <p><b>${id}</b> · ${roles[user.role]} · ${user.groups.join(" / ")}</p>
    <label class="field"><span>처리 방식</span><select name="action">
     ${list({remove:"제한 열람군 회수",deny:"문서·판본·조항 거부",disable:"계정 중지",grant:"열람군 확대 요청",allow:"거부 해제 요청",enable:"계정 재개 요청"})}
    </select></label>
    <div id="access-filter"></div>
    ${user.role==="approver"?box("이 계정은 승인자입니다. 유일한 승인자를 중지하거나 범위를 줄이면 재개·확대를 확인할 다른 승인자가 없어 게시가 중단될 수 있습니다.",true):""}
    ${field("변경 사유","reason","text","","내부 승인 문서 번호 등")}
    ${box("회수·중지는 즉시 적용됩니다. 열람 확대와 재개는 별도 승인 후 적용됩니다. 변경 후 명부를 다시 보관하세요.",true)}
    <div class="actions end">${cancel()}${submit("변경 요청","shield")}</div></form>`);
  const f=$("access");
  function filter(){
    const what=f.elements.action.value;
    const groupOptions=(what==="remove"?user.groups:a.groups.filter(k=>!user.groups.includes(k))).filter(k=>k!=="ALL");
    const isRule=["deny","allow"].includes(what);
    put("access-filter",isRule?h`<label class="field"><span>단위</span><select name="scope">
       ${list({clause:"조항 ID",doc:"규정 전체",version:"문서 판본"})}</select></label><div id="restriction"></div>`:
      ["remove","grant"].includes(what)?h`<label class="field"><span>열람군</span><select name="group" required>
       ${groupOptions.length?groupOptions.map(g=>option(g,g)):option("","변경 가능한 열람군 없음")}</select></label>`:"");
    if(!isRule)return;
    const show=()=>{const unit=f.elements.scope.value;put("restriction",unit==="clause"?field("조항 ID","id"):
      h`${field("규정 코드","doc")}${unit==="version"?field("판본","version"):""}`)};
    f.elements.scope.onchange=show;show();
  }
  f.elements.action.onchange=filter;filter();
}
export async function admin(){
  const a=await api("admin");state.admin=a;
  put("main",h`${heading("접근 및 복구","현재 조직의 계정과 복구 매체를 관리합니다. 운영자는 원문을 열 수 없습니다.",button("terminate","세션 종료","exit"))}
    <div id="error" role="alert"></div>
    ${a.due?box("게시 전 최신 백업을 확인하세요. 업무 종료 시에도 새 백업을 별도 보존하세요.",true):""}
    <div class="dual">
      <section class="card">
        <div class="between"><h2>업무 백업</h2>${icon("database",19)}</div>
        <p>${a.backup.at?"매체 확인 "+stamp(a.backup.at)+" KST":"확인한 최신 사본이 없습니다."}</p>
        <small>조직 번호　${a.org}</small>
        <div class="actions">${button("media","백업 만들기","download","primary","backup")}${button("restore","복원","clock")}</div>
      </section>
      <section class="card">
        <div class="between"><h2>독립 권한 명부 · ${a.epoch}차</h2>${icon("key",19)}</div>
        <p>${a.roster?"매체 확인 "+stamp(a.roster)+" KST":"권한 변경 후 명부를 보관하세요."}</p>
        <small>명부 번호　${a.roster_id}</small>
        <div class="actions">${button("media","명부 보관","download","","roster")}</div>
      </section>
    </div>
    ${a.restore?h`<details class="border padded"><summary>최근 복원 · ${stamp(a.restore.at)} · 명부 ${a.restore.checked_epoch}차 대조</summary>
      ${statistics(a.restore.stats)}<small>복원 직전 기준입니다. 잠금 및 명부 확인 사건이 추가됩니다.</small></details>`:""}
    <div class="panel-title"><h2>개인 계정</h2><span>문서 · 판본 · 조항 중 거부 우선</span></div>
    <div class="table-wrap border"><table><thead><tr><th>계정</th><th>역할</th><th>열람군</th><th>명시적 제한</th><th>상태</th><th>관리</th></tr></thead><tbody>
    ${a.users.map(u=>h`<tr><td><b>${u.id}</b></td><td>${roles[u.role]}</td><td>${u.groups.join(" · ")||"—"}</td>
    <td>${u.restrictions}건</td><td>${u.enabled?"사용":"중지"}</td><td>${u.role==="operator"?"—":button("change-access","변경","edit","flat",u.id)}</td></tr>`)}
    </tbody></table></div>
    <details class="border padded"><summary>최소 운영 감사 · 최근 ${a.audit.length}건</summary>
     <table><thead><tr><th>순번</th><th>사건</th><th>계정</th><th>시각</th></tr></thead>
     <tbody>${a.audit.map(i=>h`<tr><td>${i.seq}</td><td>${operations[i.action]||i.action}</td><td>${i.actor}</td><td>${stamp(i.at)}</td></tr>`)}</tbody></table></details>`);
}
async function access(form){
  const p=values(form);
  const res=await api("access",{...p,epoch:state.admin.epoch,values:p});
  close();await admin();notice(res.status==="PENDING"?"별도 승인자에게 요청했습니다.":"권한을 회수했습니다. 명부를 다시 보관하세요.");
}
export const opsClicks={
  "fresh-restore":()=>{state.pendingRestore=null;modal("빈 장비에 복원",restoreForm())},
  restore:()=>{state.pendingRestore=null;modal("기존 자료 복원",restoreForm())},
  media:(_,id)=>mediaDialog(id),"change-access":changeAccess,
  terminate:async()=>{await api("terminate");logoutLocal("실행 중인 세션을 종료했습니다.")}
};
export const opsForms={setup,"confirm-setup":confirmSetup,restore,unlock,"export-media":createMedia,"verify-media":verifyMedia,access};
opsForms.setup=create;
