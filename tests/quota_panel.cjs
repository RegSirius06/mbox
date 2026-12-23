// Run with node tests/quota_panel.cjs. No browser or production server required.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const page=fs.readFileSync(__dirname+'/../tools/mbox-admin/index.html','utf8');
const dom=new Map([...page.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],{
 value:'',textContent:'',disabled:false,reset(){},showModal(){},querySelector:()=>({}),querySelectorAll:()=>[]
}]));
const $=id=>{assert.ok(dom.has(id),id);return dom.get(id)};
const calls=[];
const sandbox={$,console,loggedIn:true,confirm:()=>true,alert:()=>{},prompt:()=>'APPLY',req:async(path,data)=>{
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
 $('allDays').value='20';$('allMode').value='keep';
 await $('allPeriods').onsubmit({preventDefault(){}});
 assert.equal(calls.at(-2).op,'period-apply');
 assert.equal(calls.at(-2).token,'b'.repeat(64));
 assert.equal(calls.at(-1).op,'status');
 console.log('Quota panel OK');
})().catch(e=>{console.error(e);process.exitCode=1});
