const el = id => document.getElementById(id);
const guide = {
  Regular:'Take turns dropping pieces. Four of your pieces in a straight line wins: across, down, or diagonally.',
  Blind:'You can see only your own pieces. Hidden pieces still support yours and fill columns. Connect four across or diagonally to win. Vertical lines do not count.',
  Sand:'Play in turns. A piece can slide sideways into a lower neighboring column, sometimes more than once. Its final spot counts. Four in any direction wins.',
  Simultaneous:'Both players choose secretly, then both pieces drop in random order. If both pick the last space in a column, only the first piece fits. Lines are checked after both drops. Two winners means a draw.',
  All:'Choose secretly at the same time. Pieces drop in random order and can slide sideways. You see only your pieces. Connect four across or diagonally. If both players make a line in one round, it’s a draw.'
};
function explain(){el('ruleTitle').textContent=el('mode').value+' rules';el('rules').textContent=guide[el('mode').value];}
el('mode').onchange=explain;
let worker, state, busy, active;
const columns=Array.from({length:7},(_,col)=>{
  const b=document.createElement('button'); b.className='column'; b.append(String(col+1));
  for(let r=0;r<6;r++){const hole=document.createElement('span');hole.className='hole';b.append(hole);}
  b.onclick=()=>{if(busy||b.disabled)return;lock('Computer is thinking…');worker.postMessage({type:'move',col});};
  el('board').append(b);return b;
});
function lock(message){busy=true;columns.forEach(b=>b.disabled=true);el('status').textContent=message;}
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
async function start(){
  if(el('start').disabled)return;
  el('start').disabled=true;
  worker?.terminate();
  if(state && !reduced()){
    lock('Clearing the board…');
    el('board').classList.add('clearing');
    await new Promise(resolve=>setTimeout(resolve,360));
    el('board').classList.remove('clearing');
  }
  el('start').disabled=false;
  worker?.terminate(); state=null; active=el('mode').value;
  columns.forEach(b=>Array.from(b.children).forEach(h=>h.className='hole'));
  lock('Loading game engine…');worker=new Worker('worker.js');
  const fail=()=>lock('Game could not load or finish. Check your connection and select New game to retry.');
  worker.onerror=fail;
  worker.onmessage=({data})=>{
    if(data.error){console.error(data.error);fail();return;}
    busy=false;
    columns.forEach((b,c)=>{
      const cells=data.board.map(row=>row[c]);
      b.setAttribute('aria-label','Column '+(c+1)+', top to bottom: '+cells.map(v=>['empty or hidden','yours','computer'][v]).join(', '));
      cells.forEach((v,r)=>{
        const hole=b.children[r];
        const win=data.winning.some(([y,x])=>y===r && x===c);
        hole.className='hole p'+v+(win?' winning':'');
        const order=data.drops.findIndex(([y,x])=>y===r && x===c);
        if(order<0||reduced())return;
        const origin=data.drops[order][2];
        const dx=columns[origin].getBoundingClientRect().left-b.getBoundingClientRect().left;
        const dy=columns[c].children[0].getBoundingClientRect().top-hole.getBoundingClientRect().bottom;
        hole.style.setProperty('--dx',dx+'px');
        hole.style.setProperty('--dy',dy+'px');
        hole.style.setProperty('--delay',(order*160)+'ms');
        hole.classList.add('dropping');
      });
      b.disabled=data.outcome!=='NONE'||!data.legal.includes(c);
    });
    let msg={NONE:'Choose a column.',Draw:'Draw. Start a new game to play again.',P1Win:'You won!',P2Win:'Computer wins.'}[data.outcome];
    if(data.chosen!==null && data.landing!==data.chosen) msg=(data.landing===null?'Your piece had no space. ':'Your piece slid to column '+(data.landing+1)+'. ')+msg;
    el('status').textContent=active+' · '+msg; state=data;
  };
  worker.postMessage({type:'start',mode:active,level:el('level').value});
}
el('start').onclick=start;explain();start();
