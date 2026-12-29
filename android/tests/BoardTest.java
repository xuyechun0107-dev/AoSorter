package com.aosorter.home;

import java.util.*;
import java.nio.file.*;
import org.json.*;
import com.aosorter.home.Board.Tile;
import com.aosorter.home.Board.Source;

public class BoardTest {
    static Map<String,String> broad=new LinkedHashMap<>();
    static Map<String,String> apps(int n,int kinds){
        Map<String,String> apps=new LinkedHashMap<>();
        String[] cats={"摄影","影音","出行","生活","办公","知识管理","AI 助手","购物","其他","安全隐私","开发","社交","财务","游戏"};
        for(int i=0;i<n;i++)apps.put("a"+i,cats[i%kinds]);
        return apps;
    }
    static void checkBlocks(){
        Layout m=new Layout();m.homeSize=8;
        Map<String,String> apps=apps(40,4);
        m.mark("a39",true,24);m.mark("a36",false,24);
        m.toggle(Collections.singletonList("a1"));
        Board row=Arrangement.arrange(m,apps,broad,24);
        assert row.pages.size()==2;
        assert row.pages.get(0).size()==8;
        assert row.pages.get(0).get(0).id().equals("a39");
        List<Tile> second=row.pages.get(1);
        assert second.get(0).folder()&&second.get(1).id().equals("a36");
        for(int i=0;i<second.size();i++)assert second.get(i).folder()==(i%4==0);
        m.packing=Layout.PAIRS;
        Board pair=Arrangement.arrange(m,apps,broad,24);
        assert pair.pages.size()==2;
        assert pair.pages.get(1).size()==8;
        for(int i=0;i<8;i++)assert pair.pages.get(1).get(i).folder()==(i%2==0);
        m.compact=true;
        Board compact=Arrangement.arrange(m,apps,broad,24);
        assert compact.pages.get(1).size()==4;
        assert compact.pages.get(1).get(0).name.equals("影音娱乐");
        m.move(Arrays.asList("a0","a4","a8","a12","a16"),"自定义");
        Board custom=Arrangement.arrange(m,apps,broad,24);
        assert custom.pages.get(1).stream().anyMatch(t->"自定义".equals(t.name));
        assert pair.complete(apps.keySet())&&row.complete(apps.keySet())&&custom.complete(apps.keySet());
    }
    static void edit()throws Exception{
        Map<String,String> apps=apps(40,4);Layout l=new Layout();
        Board b=Arrangement.arrange(l,apps,broad,24);
        l.accept(b);String before=l.snapshot();
        Board draft=b.copy();
        List<Tile> home=draft.pages.get(0);
        Tile left=home.get(0),right=home.get(1);
        assert draft.join(new Source(left,null),right,"新文件夹");
        assert right.ids.size()==2&&right.folder();
        assert !draft.join(new Source(right,null),right,"_");
        assert draft.complete(apps.keySet());
        String key=right.ids.get(1);
        assert draft.reorderMember(new Source(right,key),0)&&right.id().equals(key);
        draft.place(new Source(right,key),1,1);
        assert !right.folder()&&draft.pages.get(1).get(1).id().equals(key);
        assert draft.toDock(new Source(draft.find(key),null),0);
        assert draft.dock.size()==1;
        assert draft.complete(apps.keySet());
        draft.place(new Source(null,key),2,0);
        assert draft.pages.size()==3&&draft.pages.get(2).get(0).id().equals(key);
        draft.place(new Source(draft.find(key),null),0,1);
        assert draft.pages.size()==2&&draft.pages.get(0).get(1).id().equals(key);
        assert draft.complete(apps.keySet());
        assert before.equals(l.snapshot());
        l.accept(draft);assert !before.equals(l.snapshot());
        Layout copy=l.copy();assert copy.snapshot().equals(l.snapshot());
        copy.restore(before);assert copy.snapshot().equals(before);
        Set<String> installed=new LinkedHashSet<>(apps.keySet());installed.remove(key);installed.add("newapp");
        Board patched=draft.reconcile(installed,12);
        assert patched.complete(installed)&&patched.find("newapp")!=null&&patched.find(key)==null;
    }
    static void shelf()throws Exception{
        Board b=new Board(4);
        Tile folder=new Tile("工具",Arrays.asList("a","b"));
        b.append(folder);b.append(new Tile("c"));b.append(new Tile("d"));b.append(new Tile("e"));
        b.append(new Tile("f"));b.dock.add(new Tile("常用",Arrays.asList("g","h")));
        Set<String> ids=new HashSet<>(b.entries());b.locked.add(1);
        assert !b.toShelf(new Source(folder,null));
        assert !b.toShelf(new Source(b.find("f"),null));
        assert b.toShelf(new Source(folder,"a"))&&!folder.folder();
        assert b.toShelf(new Source(b.inDock("h"),"h"))&&!b.dock.get(0).folder();
        assert b.toShelf(new Source(b.dock.get(0),null))&&b.dock.isEmpty();
        for(String id:Arrays.asList("c","d","e"))assert b.toShelf(new Source(b.find(id),null));
        assert !b.toShelf(new Source(folder,null))&&b.pageOf(b.find("f"))==1;
        Layout m=new Layout();m.pins.add("a");m.frequent.add("h");m.accept(b);
        assert m.pins.isEmpty()&&m.frequent.isEmpty()&&m.hidden.equals(b.shelf);
        assert m.copy().board.complete(ids);
        b.locked.clear();assert b.toShelf(new Source(folder,null));
        assert b.pages.size()==1&&b.complete(ids);
    }
    static void stress()throws Exception{
        Random rnd=new Random(317L);int operations=0;
        for(int i=0;i<400;i++){
            Map<String,String> a=apps(1+rnd.nextInt(140),1+rnd.nextInt(14));
            Layout l=new Layout();l.homeSize=rnd.nextInt(25);l.packing=rnd.nextBoolean()?Layout.PAIRS:Layout.ROWS;l.compact=rnd.nextBoolean();
            int cap=4*(2+rnd.nextInt(5));
            for(String id:a.keySet()){
                int p=rnd.nextInt(10);
                if(p<3)l.mark(id,p==0,cap);
                if(p==3)l.toggle(Arrays.asList(id));
            }
            Board b=Arrangement.arrange(l,a,broad,cap);
            assert b.complete(a.keySet());
            for(int j=0;j<80;j++){
                List<String> keys=b.entries();String key=keys.get(rnd.nextInt(keys.size()));
                Tile t=b.find(key);
                Source s=new Source(t,t==null||t.folder()&&rnd.nextBoolean()?key:null);
                int page=rnd.nextInt(b.pages.size()+1),idx=rnd.nextInt(cap+1);
                switch(rnd.nextInt(5)){
                    case 0:b.toDock(s,idx);break;
                    case 1:b.reorderMember(s,idx);break;
                    case 2:Tile dst=b.find(keys.get(rnd.nextInt(keys.size())));if(dst!=null)b.join(s,dst,"test");break;
                    default:b.place(s,page,idx);break;
                }
                operations++;
                assert b.complete(a.keySet()):"lost app at operation "+operations;
            }
            assert Board.decode(b.encode()).complete(a.keySet());
        }
        System.out.println("PASS: 400 layouts, "+operations+" manual operations, no missing or duplicate apps.");
    }
    public static void main(String[] args)throws Exception{
        JSONObject cfg=new JSONObject(new String(Files.readAllBytes(Paths.get("assets/compact.json")),"UTF-8"));
        for(Iterator<String> k=cfg.keys();k.hasNext();){String name=k.next();broad.put(name,cfg.getString(name));}
        checkBlocks();edit();shelf();stress();
    }
}
