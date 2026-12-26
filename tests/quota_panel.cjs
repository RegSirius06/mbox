// Run with node tests/quota_panel.cjs. No browser or production server required.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const page=fs.readFileSync(__dirname+'/../tools/mbox-admin/index.html','utf8');
const dom=new Map([...page.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],{
 value:'',textContent:'',disabled:false,classList:{toggle(){},remove(){}},reset(){},showModal(){this.open=true},close(){this.open=false;this.onclose()},querySelector:()=>({}),querySelectorAll:()=>[]
}]));
const $=id=>{assert.ok(dom.has(id),id);return dom.get(id)};
const calls=[];
let stampCount=0;let ticker;
const sandbox={$,console,document:{hidden:false},stamp:()=>stampCount++,liveTab:'periods',
 setTimeout:fn=>{ticker=fn;return 1},clearTimeout:()=>{ticker=null},loggedIn:true,confirm:()=>true,alert:()=>{},prompt:()=>'APPLY',req:async(path,data)=>{
 assert.equal(path,'/api/action');
 calls.push(data);
 return {device_limit:'2',device_used:'1',traffic_limit_bytes:'1500000000',traffic_used_bytes:'456',
 revision:'a'.repeat(64),period:{days:30,anchor:0,end:1800000000,periods:2,paid:true,auto:true},affected:2,confirm:'b'.repeat(64)};
}};
const js=page.slice(page.indexOf('let quotaId='), page.indexOf('let opList='));
vm.runInNewContext(js,sandbox);
(async()=>{
 for(const n of ['0','1','1500000000','9223372036854775807'])assert.equal(sandbox.asBytes(sandbox.asGB(n)),n);
 assert.equal(sandbox.asBytes('0,001'),'1000000');
 sandbox.openQuota('alice');
 await new Promise(setImmediate);
 assert.equal($('quotaBytes').value,'1.5');
 assert.equal($('periodBilling').value,'paid');
 assert.equal($('periodBalance').value,'');
 assert.equal($('periodSave').disabled,false);
 $('periodForm').onsubmit({preventDefault(){}});
 await new Promise(setImmediate);
 assert.equal(calls.at(-1).op,'schedule');
 assert.equal(calls.at(-1).confirm_id,'alice');
 assert.ok(!('periods' in calls.at(-1)));
 assert.ok(ticker);
 $('quotaBytes').value='0.1';$('quotaForm').oninput();
 $('periodBalance').value='4';$('periodForm').oninput();
 await ticker();
 assert.equal($('quotaBytes').value,'0.1');
 assert.equal($('periodBalance').value,'4');
 assert.ok(stampCount>=3);
 assert.equal(calls.at(-1).op,'status');
 assert.equal(sandbox.volume(100000000),'100 МБ');
 $('quotaClose').onclick();assert.equal(ticker,null);
 $('allDays').value='20';$('allMode').value='keep';
 await $('allPeriods').onsubmit({preventDefault(){}});
 assert.equal(calls.at(-2).op,'period-preview');
 assert.equal(calls.at(-1).token,'b'.repeat(64));
 assert.equal(calls.at(-1).op,'period-apply');
 assert.ok(!('id' in calls.at(-1)));
 console.log('Quota panel OK');
})().catch(e=>{console.error(e);process.exitCode=1});
