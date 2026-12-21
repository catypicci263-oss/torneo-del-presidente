(function(){
const bc=new BroadcastChannel('mockpeer');
const peers={};
class Em{constructor(){this.h={}}on(e,f){(this.h[e]=this.h[e]||[]).push(f)}emit(e,...a){(this.h[e]||[]).forEach(f=>f(...a))}}
class Conn extends Em{constructor(peer,remote,cid){super();this.peer=peer;this.peerId=remote;this.cid=cid;this.open=false;peer.conns[cid]=this}
 send(d){bc.postMessage({type:'data',to:this.peerId,cid:this.cid,d:JSON.parse(JSON.stringify(d))})}
 close(){if(!this.open)return;this.open=false;bc.postMessage({type:'close',to:this.peerId,cid:this.cid});this.emit('close')}}
class Peer extends Em{constructor(id){super();if(typeof id!=='string')id='p'+Math.random().toString(36).slice(2);this.id=id;this.conns={};this.destroyed=false;this.disconnected=false;peers[id]=this;setTimeout(()=>this.emit('open',id),20)}
 connect(id){const cid=Math.random().toString(36).slice(2);const c=new Conn(this,id,cid);bc.postMessage({type:'conn',to:id,from:this.id,cid});return c}
 destroy(){this.destroyed=true}reconnect(){}}
bc.onmessage=e=>{const m=e.data;const p=Object.values(peers).find(x=>x.id===m.to&&!x.destroyed);if(!p)return;
 if(m.type==='conn'){const c=new Conn(p,m.from,m.cid);c.open=true;p.emit('connection',c);bc.postMessage({type:'ack',to:m.from,cid:m.cid})}
 else if(m.type==='ack'){const c=p.conns[m.cid];if(c){c.open=true;c.emit('open')}}
 else if(m.type==='data'){const c=p.conns[m.cid];if(c)c.emit('data',m.d)}
 else if(m.type==='close'){const c=p.conns[m.cid];if(c&&c.open){c.open=false;c.emit('close')}}};
window.Peer=Peer;})();
