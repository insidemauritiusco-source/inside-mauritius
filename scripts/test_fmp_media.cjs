const assert=require('node:assert/strict');const {approvedItems}=require('../fmp-media.js');
const now=Date.parse('2026-12-18T12:00:00Z');const base={approved:true,caption:'A source publication',date:'2026-12-17T12:00:00Z',url:'https://www.facebook.com/example/posts/1'};
assert.equal(approvedItems({items:[]},now).length,0);
assert.equal(approvedItems({items:[base,{...base}]},now).length,1);
for(const changes of [{approved:false},{approved:'true'},{url:'javascript:alert(1)'},{url:'https://facebook.com.evil.test/'},{url:'https://user:pass@facebook.com/'},{date:'2027-01-01T00:00:00Z'},{date:'unknown'},{caption:''}]) assert.equal(approvedItems({items:[{...base,...changes}]},now).length,0);
assert.equal(approvedItems({items:[base,{...base,url:'https://youtu.be/example',date:'2026-12-18T11:00:00Z'}]},now)[0].url,'https://youtu.be/example');
console.log('FMP media tests: empty, approval, duplicate, URL safety, timestamp, ordering passed');
// Calendar validity, leap years, and timezone handling must not depend on the browser timezone.
const feed=(date,at=now)=>approvedItems({items:[{...base,date}]},at);
const invalidDates=['2026-02-30','2026-04-31','2025-02-29','1900-02-29','2026-00-01','2026-13-01','2026-12-00','0000-12-17','2026-12-17\n','2026-12-17T23:00:00','2026-12-17T24:00:00Z','2026-12-17T23:60:00Z','2026-12-17T23:00:60Z','2026-12-17T23:00:00+14:01','2026-12-17T23:00:00+04:60','2026-12-17T23:00:00-00:00','2026-12-17T23:00:00.1234Z','2026-12-17T23:00:00Zjunk'];
for(const date of invalidDates) assert.equal(feed(date).length,0,date);
for(const date of ['2000-02-29','2024-02-29','2026-12-17T23:00:00+04:00','2026-12-17T23:00Z','2026-12-17T23:00:00.123Z']) assert.equal(feed(date).length,1,date);
assert.equal(feed('2026-12-18')[0].stamp,Date.parse('2026-12-17T20:00:00Z'));
assert.equal(feed('2026-12-18',Date.parse('2026-12-17T19:59:59Z')).length,0,'future Mauritius calendar date');
assert.equal(feed('2026-12-18T16:00:00+04:00')[0].stamp,now);
assert.equal(feed('2026-12-18T16:00:01+04:00').length,0,'future zoned timestamp');
for(const url of ['http://facebook.com/example','https://facebook.com:444/example','https://www.facebook.com.evil.test/example','https://evil.test/?next=https://facebook.com','data:text/html,example']) assert.equal(approvedItems({items:[{...base,url}]},now).length,0,url);
console.log('Strict calendar, timezone, future-date and additional unsafe URL cases passed');
