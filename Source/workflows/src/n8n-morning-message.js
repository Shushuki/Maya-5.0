// Writes the morning message from the weather and the calendar. Runs once for all items.
const ZONE = 'Europe/Oslo';
const SKY = {0:'clear sky',1:'mostly clear',2:'partly cloudy',3:'cloudy',45:'fog',48:'fog with rime',51:'light drizzle',53:'drizzle',55:'heavy drizzle',
  56:'freezing drizzle',57:'freezing drizzle',61:'light rain',63:'rain',65:'heavy rain',66:'freezing rain',67:'heavy freezing rain',71:'light snow',73:'snow',
  75:'heavy snow',77:'snow grains',80:'light rain showers',81:'rain showers',82:'heavy rain showers',85:'light snow showers',86:'heavy snow showers',
  95:'thunderstorms',96:'thunderstorms with hail',99:'thunderstorms with hail'};
const DAYS = ['SU','MO','TU','WE','TH','FR','SA'];
const DAY = 86400000;

// ---- calendar: reads the iCal text of Google Calendar, including repeating events ----
const num = (y,m,d) => Math.round(Date.UTC(y,m-1,d)/DAY);              // a date as a day number
const ymd = n => { const d = new Date(n*DAY); return {y:d.getUTCFullYear(),m:d.getUTCMonth()+1,d:d.getUTCDate(),w:d.getUTCDay()}; };
const plain = s => s.replace(/\\n/gi,' ').replace(/\\([,;\\])/g,'$1').trim();

function when(p) {
  const v = p.value.match(/^(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)(Z)?)?$/);
  if (!v) return null;
  const day = num(+v[1],+v[2],+v[3]);
  if (v[4]===undefined) return {day,all:true,zone:ZONE,h:0,i:0,s:0};
  let zone = v[7] ? 'utc' : (p.params.TZID || ZONE);
  if (!DateTime.now().setZone(zone).isValid) zone = ZONE;
  return {day,all:false,zone,h:+v[4],i:+v[5],s:+v[6]};
}
// The moment of the event's wall clock time on a day, right across summer and winter time
const moment = (t,day) => { const x = ymd(day); return DateTime.fromObject({year:x.y,month:x.m,day:x.d,hour:t.h,minute:t.i,second:t.s},{zone:t.zone}).toMillis(); };

function events(text) {
  const out = []; let e = null, inside = 0;
  for (const line of text.replace(/\r?\n[ \t]/g,'').split(/\r?\n/)) {
    if (line==='BEGIN:VEVENT') { e = {ex:[]}; inside = 0; continue; }
    if (!e) continue;
    if (line==='END:VEVENT') { out.push(e); e = null; continue; }
    if (line.startsWith('BEGIN:')) { inside++; continue; }
    if (line.startsWith('END:')) { inside--; continue; }
    if (inside) continue;
    const m = line.match(/^([A-Z-]+)((?:;[^=;:]+=(?:"[^"]*"|[^;:]*))*):(.*)$/);
    if (!m) continue;
    const params = {};
    for (const x of m[2].matchAll(/;([^=;:]+)=("[^"]*"|[^;:]*)/g)) params[x[1]] = x[2].replace(/"/g,'');
    if (m[1]==='EXDATE') for (const value of m[3].split(',')) e.ex.push({params,value});
    else e[m[1]] = {params,value:m[3]};
  }
  return out;
}

// All days of the month of this day that the rule allows, in order
function monthDays(r,first,y,m) {
  const start = num(y,m,1), length = num(m===12?y+1:y,m===12?1:m+1,1)-start, days = [];
  for (let i=0;i<length;i++) {
    const w = DAYS[ymd(start+i).w];
    if (r.BYMONTHDAY && !r.BYMONTHDAY.some(x => +x>0 ? +x===i+1 : length+ +x===i)) continue;
    if (r.BYDAY && !r.BYDAY.some(x => {
      const p = x.match(/^([+-]?\d+)?([A-Z]{2})$/);
      if (!p || p[2]!==w) return false;
      return !p[1] || (+p[1]>0 ? Math.floor(i/7)+1===+p[1] : Math.floor((length-1-i)/7)+1===-p[1]);
    })) continue;
    if (!r.BYMONTHDAY && !r.BYDAY && i+1!==first.d) continue;
    days.push(start+i);
  }
  return r.BYSETPOS ? r.BYSETPOS.map(x => days[+x>0 ? x-1 : days.length+ +x]).filter(x => x!==undefined) : days;
}

function fits(r,first,start,day) {
  const step = +(r.INTERVAL||1), x = ymd(day);
  if (r.BYMONTH && !r.BYMONTH.includes(String(x.m))) return false;
  if (r.FREQ==='DAILY') return (day-start)%step===0 && (!r.BYDAY || r.BYDAY.includes(DAYS[x.w])) && (!r.BYMONTHDAY || r.BYMONTHDAY.includes(String(x.d)));
  if (r.FREQ==='WEEKLY') {
    const from = DAYS.indexOf(r.WKST||'MO'), week = n => Math.floor((n-((ymd(n).w-from+7)%7))/7);
    return (week(day)-week(start))%step===0 && (r.BYDAY || [DAYS[first.w]]).includes(DAYS[x.w]);
  }
  if (r.FREQ==='MONTHLY') return ((x.y-first.y)*12+x.m-first.m)%step===0 && monthDays(r,first,x.y,x.m).includes(day);
  if (r.FREQ==='YEARLY') return (x.y-first.y)%step===0 && (r.BYMONTH || x.m===first.m) && monthDays(r,first,x.y,x.m).includes(day);
  return false;
}

function today(text,now) {
  const n = now.setZone(ZONE), day = num(n.year,n.month,n.day);
  const from = moment({zone:ZONE,h:0,i:0,s:0},day), to = moment({zone:ZONE,h:0,i:0,s:0},day+1);
  const all = events(text), moved = new Set(), found = [];
  for (const e of all) if (e['RECURRENCE-ID'] && e.UID) { const t = when(e['RECURRENCE-ID']); if (t) moved.add(e.UID.value+'|'+moment(t,t.day)); }
  for (const e of all) {
    const t = e.DTSTART && when(e.DTSTART);
    if (!t || (e.STATUS && e.STATUS.value==='CANCELLED')) continue;
    const z = e.DTEND && when(e.DTEND);
    const days = z ? z.day-t.day : 1;                                                        // length of an all-day event
    const length = t.all || !z ? 0 : moment(z,z.day)-moment(t,t.day);
    const add = d => {
      const a = moment(t,d);
      if (t.all ? d<=day && d+Math.max(days,1)>day : a<to && (a+length>from || a===from))
        found.push({all:t.all,start:a,end:a+length,name:plain(e.SUMMARY ? e.SUMMARY.value : '') || 'Busy',place:e.LOCATION ? plain(e.LOCATION.value) : ''});
    };
    if (!e.RRULE || e['RECURRENCE-ID']) { add(t.day); continue; }
    const r = {};
    for (const part of e.RRULE.value.split(';')) { const [k,v] = part.split('='); r[k] = k.startsWith('BY') ? v.split(',') : v; }
    const first = ymd(t.day), off = new Set(e.ex.map(when).filter(Boolean).map(x => moment(x,x.day)));
    const until = r.UNTIL ? when({params:{},value:r.UNTIL}) : null;
    const last = !until ? Infinity : until.all ? until.day : moment(until,until.day);
    const reach = t.all ? days : Math.ceil(length/DAY)+1;                                     // how far back an event can still be going on
    let count = 0;
    for (let d=t.day; d<=day+1; d++) {
      if (!r.COUNT && d<day-reach) { if (d!==t.day) { d = Math.max(d,day-reach-1); continue; } }   // nothing to count, so go straight to this week
      if (d!==t.day && !fits(r,first,t.day,d)) continue;
      if (r.COUNT && ++count>+r.COUNT) break;
      const a = moment(t,d);
      if (until && (until.all ? d : a)>last) break;
      if (off.has(a) || moved.has((e.UID ? e.UID.value : '')+'|'+a)) continue;
      add(d);
    }
  }
  return found.sort((a,b) => (b.all-a.all) || a.start-b.start).map(x => ({...x,early:x.start<from,late:x.end>=to}));
}

// ---- the message ----
const safe = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const clock = ms => DateTime.fromMillis(ms,{zone:ZONE}).toFormat('HH:mm');

function write(weather,calendar,now) {
  const n = now.setZone(ZONE), lines = [`<b>Good morning, Sir.</b>`,n.setLocale('en').toFormat('cccc d LLLL'),''];
  lines.push('<b>Weather in Brumunddal</b>');
  const d = weather && weather.daily;
  if (d && d.temperature_2m_max && d.temperature_2m_max[0]!==null) {
    const sky = SKY[d.weather_code[0]] || 'mixed weather', wet = d.precipitation_sum[0], wind = Math.round(d.wind_speed_10m_max[0]);
    const low = Math.round(d.temperature_2m_min[0]), high = Math.round(d.temperature_2m_max[0]);
    lines.push(sky[0].toUpperCase()+sky.slice(1)+', '+(low===high ? `${high}°C` : `${low} to ${high}°C`));
    lines.push(`${wet>=0.1 ? wet.toFixed(1)+' mm of rain or snow' : 'Dry'}, wind up to ${wind} m/s`);
    lines.push(`Sun ${d.sunrise[0].slice(11,16)} to ${d.sunset[0].slice(11,16)}`);
    if (low<=0 && wet>=0.1) lines.push('It can be slippery outside.');
  } else lines.push('I could not get the weather this time.');
  lines.push('','<b>Your day</b>');
  const text = calendar && typeof calendar.data==='string' ? calendar.data : '';
  if (!text.includes('BEGIN:VCALENDAR')) lines.push('I could not read your calendar this time.');
  else {
    const list = today(text,now);
    if (!list.length) lines.push('Nothing in your calendar today.');
    for (const e of list.slice(0,20)) {
      const time = e.all ? 'All day' : e.early && e.late ? 'All day' : e.early ? `Until ${clock(e.end)}` : e.end>e.start && !e.late ? `${clock(e.start)}–${clock(e.end)}` : clock(e.start);
      lines.push(`${time}  ${safe(e.name.slice(0,120))}${e.place ? ' ('+safe(e.place.slice(0,80))+')' : ''}`);
    }
    if (list.length>20) lines.push(`And ${list.length-20} more.`);
  }
  return lines.join('\n');
}

return [{json:{text:write($('Weather').first().json,$('Calendar').first().json,DateTime.now())}}];
