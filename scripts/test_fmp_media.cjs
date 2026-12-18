const assert=require('node:assert/strict');const {approvedItems}=require('../fmp-media.js');
const now=Date.parse('2026-12-18T12:00:00Z');const base={approved:true,caption:'A source publication',date:'2026-12-17T12:00:00Z',url:'https://www.facebook.com/example/posts/1'};
assert.equal(approvedItems({items:[]},now).length,0);
assert.equal(approvedItems({items:[base,{...base}]},now).length,1);
for(const changes of [{approved:false},{approved:'true'},{url:'javascript:alert(1)'},{url:'https://facebook.com.evil.test/'},{url:'https://user:pass@facebook.com/'},{date:'2027-01-01T00:00:00Z'},{date:'unknown'},{caption:''}]) assert.equal(approvedItems({items:[{...base,...changes}]},now).length,0);
assert.equal(approvedItems({items:[base,{...base,url:'https://youtu.be/example',date:'2026-12-18T11:00:00Z'}]},now)[0].url,'https://youtu.be/example');
console.log('FMP media tests: empty, approval, duplicate, URL safety, timestamp, ordering passed');
