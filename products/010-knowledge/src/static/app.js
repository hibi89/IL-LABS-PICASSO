import {$,state,h,icon,button,small,field,box,heading,submit,cancel,notice,modal,close,api,
  values,put,roles,stamp,wipe,logoutLocal,brand,protect,report,cancelled} from "./view.js";
import {inquiry,archive,inquiryForms,inquiryClicks} from "./inquiry.js";
import {manage,manageForms,manageClicks} from "./manage.js";
import {admin,setup,recovery,opsForms,opsClicks} from "./ops.js";

const themes=()=>document.documentElement.dataset.theme==="dark";
try{if(localStorage.getItem("rl-theme")==="dark")document.documentElement.dataset.theme="dark"}catch{}
function theme(){
  document.documentElement.dataset.theme=themes()?"light":"dark";
  try{localStorage.setItem("rl-theme",document.documentElement.dataset.theme)}catch{}
  for(const el of document.querySelectorAll('[data-act="theme"]'))put(el,icon(themes()?"moon":"sun",18));
}
const navigation={
  inquiry:["문의 검토","search"],records:["검토 기록","record"],manage:["자료 등록","upload"],
  approve:["게시 심사","approve"],admin:["접근 및 복구","shield"]
};
function loginScreen(message=""){
  put("app",h`<main class="entry login-layout"><div class="auth-deck">
    <div class="between">${brand()}${small("theme","화면 테마 바꾸기",themes()?"moon":"sun")}</div>
    <div class="auth-title"><div class="overline">POLICY WORKSPACE</div>
      <h1>사내 규정 검토</h1><p>개인 계정으로 승인된 원문과 개정 이력을 확인하세요.</p></div>
    <form class="flow" id="login" autocomplete="off">
      ${field("계정 ID","id","text","","개인 계정 입력")}${field("암호","password","password","","암호 입력")}
      ${submit("로그인","arrow")}</form><div id="error" role="alert">${message?box(message):""}</div>
    <div class="login-foot">${icon("shield")} 이 PC에서만 실행　·　교대 시 로그아웃</div></div>
    <aside class="intro-art" aria-hidden="true"><div class="art-meta"><span>IL LABS</span><span>RL / 01</span></div>
      <div class="sheets"><div></div><div></div><div></div></div>
      <div class="art-word">RuleLens<span>.</span></div><div class="art-meta"><span>POLICY &amp; REVISION</span><span>LOCAL</span></div>
    </aside></main>`);
  $("login").elements.id.focus();
}
async function start(){
  wipe();
  try{
    const info=await api("state");
    if(info.state==="NEW")setup();
    else if(info.state==="LOCKED")recovery();
    else loginScreen();
  }catch(err){
    if(err===cancelled)return;
    put("app",h`<main class="entry"><div class="auth-deck">${brand()}${box(err.message,true)}${button("start","다시 연결","refresh")}</div></main>`);
  }
}
async function login(form){
  const data=await api("login",values(form));
  if(!form.isConnected)return;
  wipe();
  state.token=data.token;state.profile=data.profile;
  state.last=Date.now();
  pages();
  await navigate({page:state.profile.role==="operator"?"admin":"inquiry"});
}
function pages(){
  const p=state.profile, operator=p.role==="operator";
  const items=operator?["admin"]:["inquiry","records"];
  if(p.role==="editor")items.push("manage");
  if(p.role==="approver")items.push("approve");
  put("app",h`<div class="shell" id="shell">
    <nav class="rail" aria-label="업무 메뉴">${brand()}<div class="nav-label">업무 공간</div>
      ${items.map(k=>button("go",navigation[k][0],navigation[k][1],"nav-item",k))}
      <div class="rail-bottom">${button("guide","사용 안내","book","nav-item")}
       ${button("password","암호 변경","key","nav-item")}
       <div class="identity"><div class="avatar">${icon("user",17)}</div><div><b>${p.id}</b><small>${roles[p.role]}</small></div>${small("logout","로그아웃","exit")}</div>
      </div>
    </nav>
    <div class="workspace">
      <header><div class="bar-start">${small("rail","업무 메뉴 열기 또는 접기","side")}<span class="divider"></span>
      <span class="crumb" id="crumb"></span></div>
      <div class="bar-end">
        <span class="local-tag">${icon("shield")} 로컬 전용</span><span class="divider"></span>
        <button class="profile-btn" data-act="profile" title="열람 범위">${p.id} <span>${p.groups.join(" · ")||roles[p.role]}</span>${icon("down",14)}</button>
        ${small("theme","화면 테마 바꾸기",themes()?"moon":"sun")}
      </div></header><main id="main" tabindex="-1"></main>
    </div></div>`);
}
async function navigate({page,id,initial}){
  const p=state.profile;
  if(!p||!Object.hasOwn(navigation,page))return;
  close();clearTimeout(state.hint);state.request++;state.version++;state.polling=false;state.page=page;
  for(const k of ["result","record","upload","preview","openReview","detail","admin","pendingRestore","ticket"])delete state[k];
  for(const b of document.querySelectorAll('[data-act="go"]')){
    if(b.dataset.id===page)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
  }
  put("main",h`<div id="error" role="alert"></div>`);
  put("crumb",h`규정 관리 <span>${icon("right",14)}</span> ${navigation[page][0]}`);
  $("shell").classList.remove("mobile-open");
  window.scrollTo(0,0);
  try{
    if(page==="inquiry")inquiry(initial||{});
    else if(page==="records")await archive(id);
    else if(page==="manage"||page==="approve")await manage();
    else if(page==="admin")await admin();
  }catch(err){report(err)}
}
function guide(){
  modal("RuleLens 사용 안내",h`<div class="flow guide-modal">
    <h3>사건일을 먼저 선택하세요</h3><p>기준 사건은 규정의 적용을 결정하는 행동입니다. 자료 기준일은 어느 날까지 공지된 내용을 볼지 정합니다. 실제 조회일 이후 공지는 보이지 않습니다.</p>
    <h3>적용 검토와 원문 탐색</h3><p>승인된 업무명과 일치해야 인용할 수 있습니다. 제목·본문만 일치한 후보, 상충, 수동 검토는 확정하지 않습니다. 원문 탐색에서 문서명과 ID 또는 번호로도 찾을 수 있습니다.</p>
    <h3>개정 비교와 인계</h3><p>승계 근거가 있는 두 시점을 비교합니다. 빈 구간은 폐지로 해석하지 않습니다. 기록에는 양쪽 근거 전체를 담습니다. 지정한 수신자도 현재 권한이 있어야 합니다.</p>
    <h3>원장과 복구</h3><p>작성자가 원장 3개를 검증·제출하고 운영자가 최신 업무 백업을 대조한 후 승인자가 게시합니다. 권한·판본 변경 뒤에는 권한 명부도 따로 보관하세요.</p>
    <h3>키보드와 보호</h3><p>Tab으로 이동하고 화살표와 Enter로 제안·행을 선택합니다. Esc로 닫습니다. 탭을 숨기거나 15분 동안 조작이 없으면 다시 로그인해야 합니다. 파일 복사와 촬영은 사내 규정을 따르세요.</p>
    ${box("사내에서 직접 승인한 정형 자료를 조회합니다. 법률 해석이나 지급 승인은 담당자의 책임입니다.")}</div>`);
}
function profile(){
  const p=state.profile;
  modal("현재 열람 범위",h`<div class="flow"><dl class="trace">
    <dt>조직</dt><dd>${p.name}</dd><dt>계정</dt><dd>${p.id}</dd>
    <dt>역할</dt><dd>${roles[p.role]}</dd><dt>열람군</dt><dd>${p.groups.join(" · ")||"원문 열람 없음"}</dd></dl>
    ${box("개별 문서·판본·조항에 대한 거부가 우선합니다. 사업장 필터와 기준일은 권한을 바꾸지 않습니다.")}
    <div class="actions end">${button("password","암호 변경","key")}${button("logout","로그아웃","exit","primary")}</div></div>`);
}
function password(){
  modal("개인 암호 변경",h`<form id="password" class="flow" autocomplete="off">
  ${field("사용 중인 암호","current","password")}${field("새 암호 (12자 이상)","new","password")}${field("새 암호 확인","again","password")}
  ${box("변경 후 다시 로그인하세요. 운영자는 최신 권한 명부를 보관해야 합니다.")}
  <div class="actions end">${cancel()}${submit("변경하고 로그아웃","lock")}</div></form>`);
}
async function changePassword(form){
  const p=values(form);
  if(p.new!==p.again)throw new Error("새 암호가 일치하지 않습니다.");
  await api("password",p);logoutLocal("암호가 변경되었습니다. 다시 로그인하세요.");
}
const clicks={...inquiryClicks,...manageClicks,...opsClicks,theme,close,profile,password,guide,start,
  go:(_,page)=>navigate({page}),records:()=>navigate({page:"records"}),
  rail:()=>$("shell").classList.toggle(matchMedia("(max-width:1150px)").matches?"mobile-open":"collapsed"),
  logout:()=>logoutLocal("로그아웃했습니다.")};
const forms={...inquiryForms,...manageForms,...opsForms,login,password:changePassword};
document.addEventListener("click",e=>{
  const target=e.target.closest("[data-act]")||e.target.closest("[data-row]")?.querySelector("button");
  if(!target||target.disabled||!Object.hasOwn(clicks,target.dataset.act))return;
  protect(target,()=>clicks[target.dataset.act](target,target.dataset.id));
});
document.addEventListener("submit",e=>{
  e.preventDefault();const form=e.target;
  if(!Object.hasOwn(forms,form.getAttribute("id")))return;
  // A new query supersedes a slow result. Writes are serialized, with server tickets.
  protect(form.getAttribute("id")==="query"?null:form,()=>forms[form.getAttribute("id")](form));
});
document.addEventListener("navigate",e=>navigate(e.detail));
document.addEventListener("locked",e=>loginScreen(e.detail||""));
$("modal").addEventListener("cancel",e=>{e.preventDefault();close()});
document.addEventListener("keydown",e=>{
  if(e.key==="Escape")$("shell")?.classList.remove("mobile-open");
});
for(const event of ["pointerdown","keydown","input"])document.addEventListener(event,()=>{
  if(state.token)state.last=Date.now();
},{passive:true});
setInterval(async()=>{
  if(!state.token||state.polling)return;
  const v=state.version;
  if(Date.now()-state.last>=state.profile.idle*1000){logoutLocal("유휴 시간이 지나 화면을 잠갔습니다.");return}
  state.polling=true;
  try{
    const touch=state.last>(state.ping||0);
    await api(touch?"keep":"pulse",{},2200);
    if(v===state.version)state.ping=Date.now();
  }catch(err){if(err!==cancelled&&v===state.version)logoutLocal("연결 확인이 필요합니다.")}
  finally{if(v===state.version)state.polling=false}
},1400);
function lock(){if(state.token)logoutLocal("개인정보 보호를 위해 다시 로그인하세요.")}
addEventListener("pagehide",lock);
addEventListener("pageshow",e=>{if(e.persisted)lock()});
document.addEventListener("visibilitychange",()=>{if(document.hidden)lock()});
addEventListener("offline",lock);
start();
