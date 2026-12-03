/* Local keyword retrieval for index.html opened directly from disk. */
(function () {
  const stop = new Set(("a about above after again all also am an and any are as at be because been before being below between both but by can could did do does doing down during each few for from further had has have having he her here hers him his how i if in into is it its itself just me more most my no nor not of off on once only or other our ours out over own same she should so some such than that the their theirs them then there these they this those through to too under until up very was we were what when where which while who whom why will with would you your yours").split(" "));
  const synonyms = {
    apply:["admission","application","enrollment"], application:["admission","applicant","enrollment"], admission:["apply","application","applicant","enrollment"], requirement:["qualification","eligibility","admission","enrollment"],
    enroll:["enrollment","registration","admission","subject"], enrollment:["enroll","registration","admission","subject"], register:["registration","enrollment","admission"], course:["program","subject","curriculum"], program:["course","curriculum","degree"], degree:["program","course","undergraduate"],
    shift:["shifting","transfer","program","course"], transfer:["transferee","admission","enrollment"], transferee:["transfer","admission","enrollment","requirement"], freshman:["first year","new student","admission"],
    drop:["dropping","withdrawal","subject","enrollment"], withdraw:["withdrawal","dropping","enrollment"], fee:["tuition","payment","charge","financial"], tuition:["fee","payment","charge"], pay:["payment","fee","tuition","charge"], cost:["fee","tuition","payment"], scholarship:["financial","assistance","grant","student service"],
    attendance:["absent","absence","tardiness","late","cutting"], absent:["absence","attendance","excuse","tardiness"], late:["tardiness","attendance","absent"], grade:["grading","examination","assessment","passing"], grading:["grade","examination","assessment","passing"], pass:["passing","grade","grading","examination"], fail:["failing","grade","retention","promotion"],
    discipline:["conduct","offense","violation","sanction","penalty"], punishment:["sanction","penalty","discipline","offense"], cheat:["cheating","plagiarism","dishonesty"], bully:["bullying","harassment","misconduct"], harassment:["safe spaces","sexual harassment","misconduct"],
    ojt:["internship","sipp","host training establishment","hte"], internship:["ojt","sipp","hte"], guidance:["counseling","student service","office"], counseling:["guidance","counselling","student service"], help:["service","office","assistance","guidance"],
    clearance:["graduation","graduate","requirement","office"], uniform:["attire","dress","clothing","student conduct"], phone:["mobile","gadget","electronic device","classroom"], complaint:["grievance","report","office","procedure"], rights:["responsibility","duty","student"], responsibility:["rights","duties","obligation"],
    vmgo:["vision","mission","goals","objectives"], mission:["vision","core values","goals"], vision:["mission","core values","goals"], values:["core values","mission","vision"], contact:["office","service","telephone","email"], graduate:["graduation","clearance","requirement"],
    calendar:["academic calendar","schedule","semester","school date"], date:["calendar","schedule","deadline","semester"], deadline:["date","calendar","application","enrollment"], document:["requirement","certificate","transcript","form"], service:["student services","guidance","health","library"], library:["book","circulation","reference","student service"], medical:["health service","clinic","nurse","physician"], dental:["dentist","clinic","health service"], organization:["organizational chart","student affairs","structure"], staff:["administration","faculty","personnel","office"], board:["trustee","governance","administration"], trustee:["board of trustees","governance"], major:["program","degree","course"], crim:["criminology","criminal justice"], entrep:["entrepreneurship","business"], bshm:["hospitality management"], bsit:["information technology"]
  };
  const terms = value => String(value || "").toLowerCase().match(/[a-z0-9]{2,}/g)?.filter(word => !stop.has(word)).map(word => {
    if (word.length > 5 && word.endsWith("ies")) return word.slice(0,-3)+"y";
    if (word.length > 6 && word.endsWith("ing")) { let stem=word.slice(0,-3); if(stem.length>2&&stem.at(-1)===stem.at(-2))stem=stem.slice(0,-1); return stem; }
    if (word.length > 5 && word.endsWith("ied")) return word.slice(0,-3)+"y";
    if (word.length > 5 && word.endsWith("ed")) { let stem=word.slice(0,-2); if(stem.length>2&&stem.at(-1)===stem.at(-2))stem=stem.slice(0,-1); return stem; }
    if (word.length > 4 && word.endsWith("s") && !/(ss|us|is)$/.test(word)) return word.slice(0,-1);
    return word;
  }) || [];
  const editDistance = (a,b) => { let row=Array.from({length:b.length+1},(_,i)=>i); for(let i=1;i<=a.length;i++){const next=[i];for(let j=1;j<=b.length;j++)next[j]=Math.min(next[j-1]+1,row[j]+1,row[j-1]+(a[i-1]===b[j-1]?0:1));row=next;}return row[b.length]; };
  function expand(query, vocab) {
    const primary=new Set(terms(query)), weights=new Map([...primary].map(term=>[term,2]));
    for(const term of primary){
      for(const phrase of (synonyms[term]||[]))for(const expanded of terms(phrase))if(vocab.has(expanded))weights.set(expanded,Math.max(weights.get(expanded)||0,.65));
      if(term.length>=4){let best="",ratio=.78;for(const candidate of vocab){if(Math.abs(candidate.length-term.length)>2)continue;const similarity=1-editDistance(term,candidate)/Math.max(term.length,candidate.length);if(similarity>ratio){ratio=similarity;best=candidate;}}if(best&&best!==term)weights.set(best,Math.max(weights.get(best)||0,.8));}
    }
    return {primary,weights};
  }
  function retrieve(query, docs, context="") {
    const tokenized=docs.map(doc=>terms(`${doc.title} ${doc.text}`)), sets=tokenized.map(words=>new Set(words)), vocab=new Set(sets.flatMap(words=>[...words]));
    const {primary,weights}=expand(query,vocab);
    if(context)for(const [term,weight] of expand(context,vocab).weights)weights.set(term,Math.max(weights.get(term)||0,weight*.38));
    if(!weights.size)return [];
    const avg=tokenized.reduce((n,words)=>n+words.length,0)/Math.max(tokenized.length,1), df=new Map();
    for(const term of weights.keys())df.set(term,sets.filter(words=>words.has(term)).length);
    const normalized=terms(query).join(" "), scored=[];
    docs.forEach((doc,index)=>{
      const words=tokenized[index], counts=new Map();for(const word of words)counts.set(word,(counts.get(word)||0)+1);
      const title=new Set(terms(doc.title)), norm=1.2*(.25+.75*words.length/Math.max(avg,1));let score=0;
      for(const [term,weight] of weights){const tf=counts.get(term)||0;if(!tf)continue;const freq=df.get(term)||0,idf=Math.log(1+(docs.length-freq+.5)/(freq+.5));score+=weight*idf*(tf*2.2/(tf+norm));if(title.has(term))score+=weight*idf*1.5;}
      if(normalized.length>3&&words.join(" ").includes(normalized))score+=2.5;
      if(primary.size)score+=1.4*[...primary].filter(term=>sets[index].has(term)).length/primary.size;
      if(score)scored.push({score,doc});
    });
    scored.sort((a,b)=>b.score-a.score);const results=[],used=new Set();
    for(const item of scored){const key=item.doc.topic||item.doc.url||item.doc.page;if(used.has(key))continue;used.add(key);results.push(item.doc);if(results.length===1)break;}
    return results;
  }
  function isFollowUp(question, history) {
    const text=question.toLowerCase().trim(), words=terms(question), starts=["what about","how about","and ","also ","what if","how much","how many","how long","when is","where is","which one","what are those","what does that","does it","is it","are they","can i do that","tell me more","explain more","more details","elaborate","those","that","it ","they ","them "];
    return history.length>0&&(starts.some(prefix=>text.startsWith(prefix))||(words.length<=2&&words.some(word=>["requirement","document","deadline","fee","cost","duration","process","step","contact","eligible"].includes(word))));
  }
  function _extractTwoNumbers(text) {
    const nums = String(text || "").match(/-?\d+(?:\.\d+)?/g);
    return nums && nums.length >= 2 ? [parseFloat(nums[0]), parseFloat(nums[1])] : null;
}
function _mathReply(question) {
    const lowered = String(question || "").toLowerCase();
    const triggers = ["add", "plus", "sum", "total", "calculate", "+", "combine"];
    if (!triggers.some(t => lowered.includes(t))) return null;
    const pair = _extractTwoNumbers(question);
    if (!pair) return null;
    const a = pair[0], b = pair[1], result = a + b;
    const fmt = n => n === Math.floor(n) ? String(Math.floor(n)) : String(n);
    return `The sum of ${fmt(a)} and ${fmt(b)} is ${fmt(result)}.`;
}
function localAnswer(question, history=[]) {
    const mathResult = _mathReply(question);
    if (mathResult) return {answer: mathResult, sources: []};
    const knowledge=window.ACC_KNOWLEDGE||{website:[]}, docs=knowledge.website||[];
    const normalizedQuestion=String(question).toLowerCase().match(/[a-z0-9]+/g)?.join(" ")||"";
    for(const intent of (knowledge.intents||[]))for(const pattern of (intent.patterns||[])){
      const normalizedPattern=String(pattern).toLowerCase().match(/[a-z0-9]+/g)?.join(" ")||"";
      if(normalizedPattern&&(normalizedQuestion===normalizedPattern||normalizedQuestion.startsWith(normalizedPattern+" ")||normalizedPattern.includes(normalizedQuestion))&&intent.responses?.length)
        return {answer:intent.responses[0],sources:[]};
    }
    let context="";
    if(isFollowUp(question,history)){
      const previousUser=[...history].reverse().find(turn=>turn.role==="user")?.text||"", previousAnswer=[...history].reverse().find(turn=>turn.role==="model")?.text||"";
      context=`${previousUser} ${previousAnswer.slice(0,350)}`;
    }
    const matches=retrieve(question,docs,context);
    if(!matches.length)return {answer:missingDetailAnswer(question),sources:[]};
    const vocab=new Set(docs.flatMap(doc=>terms(doc.text))), {weights}=expand(question,vocab);
    if(context)for(const [term,weight] of expand(context,vocab).weights)weights.set(term,Math.max(weights.get(term)||0,weight*.38));
    const snippets=matches.map(doc=>{
      const sentences=doc.text.trim().split(/(?<=[.!?])\s+(?=[A-Z0-9])/), ranked=[];
      sentences.forEach((sentence,index)=>{const score=[...new Set(terms(sentence))].reduce((sum,term)=>sum+(weights.get(term)||0),0);if(score)ranked.push({score,index,sentence});});
      ranked.sort((a,b)=>b.score-a.score);const excerpt=doc.text.includes("\n- ")?doc.text:(ranked.length?ranked.slice(0,2).sort((a,b)=>a.index-b.index).map(item=>item.sentence).join(" "):doc.text);
      const source=`[${doc.title||"ACC website"}](${doc.url||"https://accabuyog.com/home/"})`;
      const updated=doc.updated?new Date(`${doc.updated}T00:00:00Z`).toLocaleDateString("en-GB",{day:"2-digit",month:"short",year:"numeric",timeZone:"UTC"}):"25 Nov 2026";
      const header=`ACC KB | Source: ${doc.source||"accabuyog.com"} | Updated ${updated}`;
      return `${header}\n${excerpt}\nSource: ${source}`;
    });
    return {answer:snippets.join("\n\n"),sources:matches.map(doc=>({title:doc.title,page:doc.page,url:doc.url}))};
  }
  function missingDetailAnswer(question) {
    const text=String(question).toLowerCase();let office="the relevant ACC office";
    if(/scholarship|financial aid|financial assistance/.test(text))office="Scholarship and Financial Assistance Office";
    else if(/fee|fees|tuition|payment|cost/.test(text))office="Finance Office";
    else if(/library|book loan|fine|librarian/.test(text))office="College Librarian";
    else if(/clinic|medical|health|dental|physician/.test(text))office="School Clinic";
    else if(/calendar|date|semester|exam schedule|deadline/.test(text))office="Registrar or class coordinator";
    else if(/board of trustees|trustee/.test(text))office="College President’s Office";
    else if(/organizational chart|reporting line|osa|osas/.test(text))office="Office of Student Affairs and Services (OSAS)";
    else if(/staff|who is|director|dean|registrar/.test(text))office="OSAS or the relevant office";
    else if(/admission|transferee|freshman|enrollment|document|requirement|course|program|degree|slot/.test(text))office="Registrar or Admission Office";
    else if(/vision|mission|values|goal|history|founded|address|seal/.test(text))office="College President’s Office or the official ACC website";
    return `That detail isn't specified in this ACC KB. Please ask the ${office}.`;
  }
  window.localACCAnswer=localAnswer;
})();
