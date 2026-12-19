(() => {
  const KEY = "projectPropertyLocalV1";
  const suggestions = [
    "Clear and organise one small surface for 10 minutes.",
    "Take a 15-minute walk, if safe and practical.",
    "Prepare tomorrow's clothes and essentials.",
    "Complete one postponed household task.",
    "Spend 20 focused minutes on a personal project.",
    "Write a short plan for tomorrow's three priorities.",
    "Drink a glass of water and take a five-minute screen break.",
    "Sort one folder of digital files for 10 minutes.",
    "Read for 15 minutes without multitasking.",
    "Do a brief, comfortable stretch; stop if anything hurts."
  ];
  const $ = id => document.getElementById(id);
  const blank = () => ({settings:{name:"",limit:3,window:"day",boundaries:"",inventory:""},tasks:[],history:[]});
  let state = load();
  function load(){ try { return {...blank(), ...JSON.parse(localStorage.getItem(KEY) || "{}")}; } catch { return blank(); } }
  function save(){ localStorage.setItem(KEY, JSON.stringify(state)); render(); }
  function stamp(){ return new Date().toLocaleString(); }
  function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
  function addTask(text){
    text = text.trim();
    if(!text) return;
    if(state.tasks.filter(t=>!t.done).length >= Number(state.settings.limit)){
      alert("You have reached the active task limit. Complete or remove an assignment first."); return;
    }
    state.tasks.unshift({id:crypto.randomUUID ? crypto.randomUUID() : String(Date.now()+Math.random()),text,done:false,created:stamp()});
    save();
  }
  function render(){
    $("displayName").value=state.settings.name||"";
    $("taskLimit").value=String(state.settings.limit||3);
    $("window").value=state.settings.window||"day";
    $("boundaries").value=state.settings.boundaries||"";
    $("inventory").value=state.settings.inventory||"";
    const active=state.tasks.filter(t=>!t.done).length;
    $("taskCount").textContent=`${active} / ${state.settings.limit||3}`;
    $("taskList").innerHTML=state.tasks.length?state.tasks.map(t=>`<div class="task-item ${t.done?"done":""}"><input type="checkbox" data-toggle="${escapeHtml(t.id)}" ${t.done?"checked":""} aria-label="Mark task complete"><div class="task-copy">${escapeHtml(t.text)}<div class="task-meta">${escapeHtml(t.created)}</div></div><button class="remove-task" data-remove="${escapeHtml(t.id)}" aria-label="Remove task">×</button></div>`).join(""):'<div class="empty">No assignments yet. Add one or request a suggested task.</div>';
    const unfinished=state.tasks.filter(t=>!t.done);
    $("reviewTask").innerHTML='<option value="">Select a task</option>'+unfinished.map(t=>`<option value="${escapeHtml(t.id)}">${escapeHtml(t.text)}</option>`).join("");
    $("history").innerHTML=state.history.length?state.history.slice(0,12).map(h=>`<div class="history-item">${escapeHtml(h.note)}<small>${escapeHtml(h.task)} · ${escapeHtml(h.when)}</small></div>`).join(""):'<div class="empty">No activity recorded.</div>';
  }
  $("saveSettings").addEventListener("click",()=>{
    state.settings={name:$("displayName").value.trim(),limit:Number($("taskLimit").value),window:$("window").value,boundaries:$("boundaries").value,inventory:$("inventory").value};
    save(); $("settingsSaved").textContent="Parameters saved on this device.";
  });
  $("addTask").addEventListener("click",()=>{addTask($("taskInput").value);$("taskInput").value="";});
  $("taskInput").addEventListener("keydown",e=>{if(e.key==="Enter")$("addTask").click();});
  $("generateTask").addEventListener("click",()=>addTask(suggestions[Math.floor(Math.random()*suggestions.length)]));
  $("taskList").addEventListener("change",e=>{
    const id=e.target.dataset.toggle;if(!id)return;
    const task=state.tasks.find(t=>t.id===id);if(task){task.done=e.target.checked;if(task.done)state.history.unshift({task:task.text,note:"Assignment marked complete.",when:stamp()});save();}
  });
  $("taskList").addEventListener("click",e=>{
    const id=e.target.dataset.remove;if(!id)return;
    state.tasks=state.tasks.filter(t=>t.id!==id);save();
  });
  $("clearDone").addEventListener("click",()=>{state.tasks=state.tasks.filter(t=>!t.done);save();});
  $("submitReview").addEventListener("click",()=>{
    const id=$("reviewTask").value, note=$("evidence").value.trim();
    const task=state.tasks.find(t=>t.id===id);
    if(!task){$("reviewMessage").textContent="Select an active assignment first.";return;}
    if(!note){$("reviewMessage").textContent="Write a brief completion note first.";return;}
    state.history.unshift({task:task.text,note,when:stamp()});
    task.done=true;$("evidence").value="";$("reviewMessage").textContent="Completion note recorded locally.";
    save();
  });
  $("clearHistory").addEventListener("click",()=>{if(confirm("Clear all activity history?")){state.history=[];save();}});
  $("resetAll").addEventListener("click",()=>{if(confirm("This permanently clears this app's data from this browser. Export a backup first if needed. Continue?")){localStorage.removeItem(KEY);state=blank();render();}});
  $("exportBtn").addEventListener("click",()=>{
    const blob=new Blob([JSON.stringify(state,null,2)],{type:"application/json"});
    const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="project-property-backup.json";a.click();URL.revokeObjectURL(url);
  });
  render();
})();