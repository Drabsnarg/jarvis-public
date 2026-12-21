"""A109: exercise the browser's pure geometry, scheduling and palette logic under Node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / '20_SRC/jarvis_gui/static/sphere-core.js'

class SphereCore(unittest.TestCase):
    def js(self, body):
        node = shutil.which('node')
        if not node:
            self.skipTest('node.js is not installed here')
        cp = subprocess.run([node, '-e', 'const c=require(' + json.dumps(str(CORE)) + '); const assert=require("assert/strict");' + body], capture_output=True, text=True, timeout=30)
        self.assertEqual(cp.returncode, 0, cp.stderr)

    def test_labels_clear_nodes_labels_and_view(self):
        self.js('''
        const items=Array.from({length:12},(_,i)=>({id:String(i),x:120+(i%4)*80,y:100+Math.floor(i/4)*80,r:18,w:90,h:26,priority:i===0?100:10}));
        const discs=items.map(i=>({x:i.x,y:i.y,r:i.r}));
        const out=c.placeLabelsAvoid(items,discs,{view:{w:600,h:400}});
        assert.ok(out['0']); assert.ok(Object.keys(out).length>=8);
        const boxes=items.filter(i=>out[i.id]).map(i=>({l:out[i.id].x-i.w/2,r:out[i.id].x+i.w/2,t:out[i.id].y-i.h/2,b:out[i.id].y+i.h/2}));
        assert.deepEqual(c.labelClashes(boxes,discs),{pairs:0,onNodes:0});
        boxes.forEach(b=>assert.ok(b.l>=0&&b.r<=600&&b.t>=0&&b.b<=400));
        // A109C (P34-01): a leaf label with no room is hidden; Jarvis, a group or a focused part never is
        assert.deepEqual(c.placeLabelsAvoid([{id:'x',x:5,y:5,r:20,w:500,h:500,priority:10}],[],{view:{w:100,h:100}}),{});
        assert.equal(c.placeLabelsAvoid([{id:'x',x:5,y:5,r:20,w:500,h:500,priority:100}],[],{view:{w:100,h:100}}).x.tier,3);
        assert.deepEqual(c.placeLabelsAvoid(items,discs,{view:{w:600,h:400}}),out);
        ''')

    def test_jarvis_and_groups_always_get_a_label_and_leaves_yield(self):
        # A109C (P34-01): a tight cluster: Jarvis (80) and a group (70) ringed by leaves on every side.
        self.js('''
        const leaves=[];
        for(let k=0;k<24;k++){const a=k*Math.PI/12; for(const R of [34,62]) leaves.push({id:'l'+k+'_'+R,x:300+R*Math.cos(a),y:200+R*Math.sin(a),r:12,w:70,h:20,priority:10});}
        const root={id:'jarvis',x:300,y:200,r:18,w:80,h:24,priority:80}, group={id:'grp',x:330,y:200,r:14,w:120,h:24,priority:70};
        const items=leaves.concat([root,group]), discs=items.map(i=>({id:i.id,x:i.x,y:i.y,r:i.r}));
        const out=c.placeLabelsAvoid(items,discs,{view:{w:600,h:400}});
        assert.ok(out.jarvis&&out.grp,'both always shown');
        const box=(i)=>({id:i.id,l:out[i.id].x-i.w/2,r:out[i.id].x+i.w/2,t:out[i.id].y-i.h/2,b:out[i.id].y+i.h/2});
        const must=[root,group].map(box), shownLeaves=leaves.filter(i=>out[i.id]).map(box);
        assert.ok(out.jarvis.tier<=1&&out.grp.tier<=1,'never over Jarvis, a group or a label');
        assert.deepEqual(c.labelClashes(must,[root,group]),{pairs:0,onNodes:0});
        assert.deepEqual(c.labelClashes(must.concat(shownLeaves),[]).pairs,0,'leaves yield: no label overlaps');
        assert.equal(c.labelClashes(shownLeaves,discs).onNodes,0,'a leaf label never covers a node');
        assert.ok(shownLeaves.length<leaves.length,'some leaves had to yield here');
        assert.equal(c.MUST,70);
        assert.ok(c.priority({id:'x',kind:'leaf'},'x',null)>=c.MUST,'a hovered part counts as must-show');
        ''')

    def test_curves_rims_and_constant_screen_distance(self):
        self.js('''
        for(const b of [[10,0,0],[0,0,10]]) {
          const a=[0,0,0], control=c.control(a,b), rr=c.rimRange(a,control,b,1,2);
          assert.ok(control.every(Number.isFinite));
          assert.ok(Math.abs(Math.hypot(...c.bezier(a,control,b,rr[0]))-1)<1e-7);
          assert.ok(Math.abs(Math.hypot(...c.bezier(a,control,b,rr[1]).map((v,i)=>v-b[i]))-2)<1e-7);
        }
        const pts=Array.from({length:101},(_,i)=>{const p=c.bezier([0,0,0],[50,90,0],[100,0,0],i/100);return {x:p[0],y:p[1]};});
        const acc=c.arcTable(pts), total=acc.at(-1);
        assert.ok(total>100); assert.equal(c.atLength(acc,-1),0); assert.equal(c.atLength(acc,total+1),100);
        let previous=null;
        for(let d=0;d<total;d+=2){const at=c.atLength(acc,d),i=Math.floor(at),f=at-i;const p={x:pts[i].x+(pts[i+1].x-pts[i].x)*f,y:pts[i].y+(pts[i+1].y-pts[i].y)*f};assert.ok(c.offPath(p,pts)<1e-8);if(previous)assert.ok(Math.abs(Math.hypot(p.x-previous.x,p.y-previous.y)-2)<0.01);previous=p;}
        ''')

    def test_routes_use_common_ancestor_and_closed_group(self):
        self.js('''
        const ix=c.index({root:'r',nodes:[{id:'r',parent:null},{id:'g',parent:'r',group:true},{id:'a',parent:'g'},{id:'b',parent:'r'}]});
        assert.deepEqual(c.route(ix,{g:true},'a','b'),['a','g','r','b']);
        const ev=c.eventLine(ix,['a','b'],{});
        assert.deepEqual(c.route(ix,{},ev.from,ev.to),['g','r','b']);
        assert.deepEqual(c.route(ix,{},'b','b'),['b']);assert.equal(c.route(ix,{},'missing','b'),null);
        assert.deepEqual(['alert','heartbeat','training','other'].map(kind=>c.eventKind({kind})),['alert','heartbeat','ai','data']);
        ''')

    def test_zoom_out_never_moves_a_wide_fitted_view_closer(self):
        source = CORE.with_name('sphere.js')
        self.js("const spherePath=" + json.dumps(str(source)) + ";" + r'''
        const vm=require('vm'),fs=require('fs');
        const text=fs.readFileSync(spherePath,'utf8');
        const zoom=text.slice(text.indexOf('function zoom(f)'),text.indexOf('function bindPointer()'));
        const st={goal:{r:85},cam:{r:85},tween:null};
        const context={st,MOTION:{ease:false},saveView:()=>{},kick:()=>{}};
        vm.runInNewContext(zoom+'; zoom(1.1);',context);
        assert.equal(st.goal.r,90);assert.equal(st.cam.r,90);
        vm.runInNewContext('zoom(0.9)',context);assert.equal(st.goal.r,81);
        st.goal.r=6;vm.runInNewContext('zoom(0.9)',context);assert.equal(st.goal.r,6);
        ''')

    def test_frame_modes_and_reduced_motion(self):
        self.js('''
        const o={hidden:false,moving:false,now:100,activeUntil:99,breathing:false};
        assert.equal(c.frameMode(o),'still');assert.equal(c.frameMode({...o,breathing:true}),'low');
        assert.equal(c.frameMode({...o,moving:true}),'smooth');assert.equal(c.frameMode({...o,activeUntil:101}),'smooth');
        assert.equal(c.frameMode({...o,hidden:true,moving:true}),'paused');
        assert.equal(c.motion(true).dot,false);assert.equal(c.motion(true).ease,false);assert.equal(c.motion(true).breathe,false);
        ''')

    def test_remembered_view_rejects_damage_and_drops_extra_data(self):
        self.js('''
        const v={theta:20,phi:1,r:34,tx:0,ty:1,tz:2,secret:'drop'};
        assert.deepEqual(Object.keys(c.cleanView(v)).sort(),['phi','r','theta','tx','ty','tz']);
        assert.ok(c.cleanView(v).theta<Math.PI*2);
        for(const bad of [null,[],{}, {...v,r:5},{...v,r:91},{...v,phi:0},{...v,tx:81},{...v,theta:NaN},{...v,tz:Infinity},{...v,ty:'1'}])assert.equal(c.cleanView(bad),null);
        ''')

    def test_palette_actions_reuse_existing_permission_wrappers(self):
        palette = CORE.with_name('palette.js')
        self.js("const palettePath=" + json.dumps(str(palette)) + ";" + r''' 
        const vm=require('vm'),fs=require('fs'),calls=[];
        const context={window:{UI:{el:()=>{}},JarvisSphereCore:c,location:{hash:''},
          JarvisActions:{pauseResume:(...args)=>calls.push(['pauseResume',...args]),request:(...args)=>calls.push(['request',...args])},
          JarvisSphere:{graph:()=>({sphere:{nodes:[{id:'agent:a',label:'<img onerror=evil()>',visual:'idle'}]}})},
          JarvisOverlay:{open:id=>calls.push(['open',id])},JarvisDrawer:name=>calls.push(['drawer',name])},
          document:{getElementById:()=>null,addEventListener:()=>{}},setTimeout:()=>{}};
        vm.runInNewContext(fs.readFileSync(palettePath,'utf8'),context);
        const items=context.window.JarvisPalette.items();assert.equal(calls.length,0);
        const risky=items.filter(i=>i.risk);assert.equal(risky.length,4);
        risky.forEach(i=>{assert.equal(i.hint,'asks first');i.run();});
        assert.deepEqual(calls,[['pauseResume','pause','all'],['pauseResume','resume','all'],['request','backup_now'],['request','test_alert']]);
        items.find(i=>i.kind==='Agent').run();assert.deepEqual(calls.at(-1),['open','agent:a']);
        assert.ok(items.find(i=>i.kind==='Agent').label.includes('<img onerror=evil()>'));
        ''')

    def test_palette_requires_all_words_and_ranks_word_starts(self):
        self.js('''
        const items=[{label:'Restart chat'},{label:'Chat'},{label:'Watch',keywords:'chat agent'},{label:'Agent',hint:'idle'}];
        assert.equal(c.rank(items,'CHAT')[0].label,'Chat');
        assert.deepEqual(c.rank(items,'chat agent').map(i=>i.label),['Watch']);
        assert.deepEqual(c.rank(items,'nonexistent'),[]);assert.equal(c.rank(items,'',2).length,2);
        const ties=[{label:'One'},{label:'Two'}];assert.deepEqual(c.rank(ties,''),ties);
        ''')

if __name__ == '__main__':
    unittest.main()
