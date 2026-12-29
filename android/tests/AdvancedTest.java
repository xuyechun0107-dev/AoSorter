package com.aosorter.home;

import org.json.*;
import java.util.*;
import com.aosorter.home.Board.Tile;
import com.aosorter.home.Board.Source;
import static com.aosorter.home.Layout.*;

public class AdvancedTest {
    static final Map<String,String> broad=new LinkedHashMap<>();
    static final Arrangement.Data data=new Arrangement.Data();
    static final String[] categories={"出行","阅读","摄影","音乐","工具","其他","系统工具","系统生活","系统服务"};
    static Map<String,String> apps(int n){
        Map<String,String> result=new LinkedHashMap<>();
        for(int i=0;i<n;i++){
            String id="app"+i;result.put(id,categories[i%categories.length]);
            data.names.put(id,"a"+(9000-i));
            data.colors.put(id,new Palette.Tone((i%11)*90,500));
            if(i%5!=0)data.launches.put(id,i+1);
        }
        return result;
    }
    static Board plan(Layout l,Map<String,String> apps,int capacity){
        String before=l.snapshot();
        Board b=Arrangement.plan(l,apps,broad,capacity,data).board;
        assert b.complete(apps.keySet());
        assert before.equals(l.snapshot()):"planning mutated the draft";
        return b;
    }
    static List<String> ids(List<Tile> tiles){
        List<String> result=new ArrayList<>();for(Tile tile:tiles)result.addAll(tile.ids);return result;
    }
    static void colors(){
        int[] tones={40,120,200,350,500,700,810,940,1050,1500,1980};
        String[] shades="大红 橙色 明黄 正绿 青色 正蓝 紫色 玫粉 墨黑 中灰 纯白".split(" ");
        Map<String,Palette.Tone> colors=new LinkedHashMap<>();
        for(int i=0;i<tones.length;i++)for(int j=0;j<2;j++)colors.put("i"+i+j,new Palette.Tone(tones[i],500));
        colors.put("missing",Palette.UNKNOWN);
        for(int i=0;i<11;i++){
            List<Tile> tiles=Palette.arrange(colors.keySet(),colors,i,true,Collections.emptySet());
            for(int j=0;j<11;j++)assert tiles.get(j).name.equals(shades[(i+j)%11]);
            assert tiles.get(11).id().equals("missing");
            assert ids(tiles).equals(ids(Palette.arrange(colors.keySet(),colors,i,false,Collections.singleton("i00"))));
        }
        colors.clear();
        for(int n=1;n<100;n++){
            colors.put("k"+n,Palette.rgb(255,0,0));
            List<Tile> tiles=Palette.arrange(colors.keySet(),colors,0,true,Collections.emptySet());
            assert tiles.size()==(n+8)/9;
            if(n>1)for(Tile f:tiles)assert f.ids.size()>=2&&f.ids.size()<=9;
            if(n==10)assert tiles.get(0).ids.size()==8&&tiles.get(1).ids.size()==2;
            if(n==13){
                Set<String> stars=new LinkedHashSet<>(Arrays.asList("k1","k4","k12"));
                List<Tile> t=Palette.arrange(colors.keySet(),colors,0,true,stars);
                assert t.get(0).ids.size()==7&&t.get(1).id().equals("k1")&&t.get(2).id().equals("k4");
                assert t.get(3).ids.size()==3&&t.get(4).id().equals("k12");
            }
        }
        assert Palette.dominant(new int[]{0,0})==Palette.UNKNOWN;
        assert Palette.dominant(new int[]{0xffff0000,0xfff00000,0xffffffff,0}).band==0;
        assert Palette.rgb(100,100,100).band==9;
        assert Palette.rgb(24,84,245).band==5;
        colors.clear();
        for(int h:new int[]{700,810})for(int level:new int[]{800,450,200})for(int i=0;i<2;i++)
            colors.put(h+"."+level+"."+i,new Palette.Tone(h,level));
        List<Tile> tonesInOrder=Palette.arrange(colors.keySet(),colors,5,true,Collections.emptySet());
        String[] expected="浅蓝 正蓝 深蓝 深紫 紫色 浅紫".split(" ");
        for(int i=0;i<6;i++)assert tonesInOrder.get(i).name.equals(expected[i]):tonesInOrder.get(i).name;
    }
    static void compareModes(){
        Map<String,String> apps=new LinkedHashMap<>();
        apps.put("musicB","音乐");apps.put("map","出行");apps.put("musicA","音乐");
        apps.put("book","阅读");apps.put("musicC","音乐");
        Layout l=new Layout();l.homeSize=1;l.packing=PAIRS;
        Board source=new Board(PAGE_SIZE);
        source.append(new Tile("musicB"));source.pages.add(new ArrayList<>());
        for(String id:apps.keySet())if(!id.equals("musicB"))source.append(new Tile(id));
        l.accept(source);
        Arrangement.Data sample=new Arrangement.Data();
        sample.colors.put("book",Palette.rgb(255,0,0));
        for(String id:apps.keySet())sample.colors.putIfAbsent(id,Palette.rgb(0,0,255));
        Board byGroup=Arrangement.plan(l,apps,broad,PAGE_SIZE,sample).board;
        l.mode=FREQUENCY;
        Board noHistory=Arrangement.plan(l,apps,broad,PAGE_SIZE,sample).board;
        assert byGroup.fingerprint().equals(noHistory.fingerprint());
        sample.launches.put("musicA",8);
        String[] first={"map","musicA","musicB","book"};
        for(int mode=CATEGORY;mode<=COLOR;mode++){
            l.mode=mode;
            Board result=Arrangement.plan(l,apps,broad,PAGE_SIZE,sample).board;
            assert result.complete(apps.keySet());
            assert result.pages.get(0).get(0).id().equals(first[mode]):result.fingerprint();
            if(mode==CATEGORY)assert result.find("musicB").direct.contains("musicA");
        }
        System.out.println("PASS: identical category and frequency previews without history in sample; first slot with 8 musicA launches: "+Arrays.toString(first));
    }
    static void matrix(){
        Map<String,String> icons=apps(84);
        int runs=0;
        for(int mode=0;mode<4;mode++)for(int style=0;style<5;style++)for(int flags=0;flags<32;flags++){
            Layout l=new Layout();
            l.packing=style;l.mode=mode;l.compact=(flags&1)>0;l.keepHome=(flags&2)>0;l.colorFolders=(flags&4)>0;
            l.target=(flags&8)>0?2:0;l.systemLimit=flags%4;l.order=flags%5;
            Board b=new Board(24);b.dock.add(new Tile("app0"));
            for(int i=1;i<84;i++)b.append(new Tile("app"+i));
            if((flags&16)>0)b.locked.add(1);
            l.accept(b);
            l.frequent.addAll(Arrays.asList("app6","app8","app53","app59","app80"));
            l.pins.add("app55");
            l.scenes.add(new Scene("阅读",false));
            l.setRule("通勤",2,Arrays.asList("app50","app51","app52","app54"),Arrays.asList("app54","app51"));
            if(mode!=LOCAL)l.hidden.add("app69");
            Board p=plan(l,icons,24);
            if(l.keepHome||mode==LOCAL)assert ids(p.pages.get(0)).equals(ids(b.pages.get(0)));
            else{
                assert p.pageOf(p.find("app55"))==0;
                int groups=0;
                for(List<Tile> page:p.pages)for(Tile t:page)if(systemCategory(t.name))groups++;
                assert groups==l.systemLimit:groups+" "+l.systemLimit+" mode="+mode+" style="+style+" flags="+flags;
                if(l.mode==COLOR)assert !p.find("app6").folder();
            }
            if((flags&16)>0)assert ids(p.pages.get(1)).equals(ids(b.pages.get(1)));
            if(mode==LOCAL){assert p.pages.size()==b.pages.size();assert p.dockIds().equals(b.dockIds());}
            else {
                assert p.shelf.contains("app69");
                int page=p.pageOf(p.find("app82"));assert "阅读".equals(p.titles.get(page));
                if(l.grouped()){
                    Tile folder=p.find("app50");assert folder.name.equals("通勤");
                    assert p.width(folder)==3&&folder.direct.get(0).equals("app54");
                }
            }
            l.accept(p);String state=l.snapshot();assert l.copy().snapshot().equals(state);
            runs++;
        }
        System.out.println("PASS: "+runs+" combinations of modes, colors, system folders, targets, locks, custom shortcuts and dedicated pages");
    }
    static void actions()throws Exception{
        Layout old=new Layout();old.restore("{\"pairs\":true,\"homeSize\":8}");
        assert old.packing==PAIRS&&!old.keepHome&&old.homeSize==8;
        Map<String,String> icons=apps(72);
        Layout l=new Layout();l.homeSize=4;l.packing=MIXED;
        l.frequent.addAll(Arrays.asList("app0","app9","app18"));
        Board b=plan(l,icons,24);
        assert b.width(b.find("app27"))==4;
        List<Tile> rows=b.pages.get(1);
        Tile f=rows.get(0);
        assert b.width(f)==4;
        String inner=f.id(),outer=f.direct.get(0);
        assert b.swapDirect(f,inner,0);
        assert f.direct.get(0).equals(inner)&&f.ids.contains(outer);
        assert b.moveBlock(f,1,4,false);
        assert b.width(f)==4&&b.complete(icons.keySet());
        assert b.moveBlock(f,1,0,true);
        assert rows.get(0)==f&&b.complete(icons.keySet());
        b.locked.add(1);
        assert !b.moveBlock(f,0,0,false)&&!b.swapDirect(f,f.id(),0);
        assert !b.movePage(1,0)&&!b.toDock(new Source(f,f.id()),0);
        assert b.place(new Source(rows.get(1),null),0,0)==null;
        assert b.complete(icons.keySet());
        Scene general=new Scene("生活服务",false),specific=new Scene("出行",false);
        l.scenes.add(general);l.scenes.add(specific);
        assert l.membership(icons.keySet(),icons,broad).get("app0")==specific;
        l.assign(general,"app0",true);assert l.membership(icons.keySet(),icons,broad).get("app0")==general;
        l.assign(general,"app0",false);assert l.membership(icons.keySet(),icons,broad).get("app0")==specific;
        l.pins.add("app0");assert !l.membership(icons.keySet(),icons,broad).containsKey("app0");
        l=new Layout();l.mode=FREQUENCY;l.homeSize=3;l.packing=FLAT;
        l.frequent.addAll(Arrays.asList("app0","app2","app8"));
        for(int order=0;order<5;order++){
            l.order=order;
            Board tested=plan(l,icons,24);
            String first=tested.pages.get(1).get(0).id();
            assert first.equals(new String[]{"app8","app2","app8","app0","app8"}[order]):first;
        }
        Map<String,String> small=apps(12);l=new Layout();l.homeSize=4;l.target=1;l.packing=FLAT;
        assert plan(l,small,24).pages.size()==1;
    }
    static void dockFolders()throws Exception{
        Map<String,String> icons=apps(40);
        Board old=Board.decode(new JSONObject("{\"capacity\":24,\"screens\":[[\"app4\"]],\"dock\":[\"app0\",\"app1\",\"app2\",\"app3\"]}"));
        Board b=old.reconcile(icons.keySet(),24);
        Tile a=b.dock.get(0),z=b.dock.get(3);
        assert b.dock.size()==4&&b.complete(icons.keySet());
        String full=b.fingerprint();
        assert !b.toDock(new Source(b.find("app4"),null),1)&&b.fingerprint().equals(full);
        assert b.join(new Source(b.find("app4"),null),a,"常用");
        assert a.folder()&&b.dock.size()==4;
        assert b.join(new Source(z,null),a,"忽略");
        assert b.dock.size()==3&&a.ids.equals(Arrays.asList("app0","app4","app3"));
        assert b.reorderMember(new Source(a,"app3"),0)&&a.id().equals("app3");
        assert b.toDock(new Source(a,null),2)&&b.dock.get(2)==a;
        Tile extra=b.find("app5");
        assert b.join(new Source(b.find("app6"),null),extra,"两项");
        assert b.toDock(new Source(extra,null),0)&&extra.folder();
        assert !b.join(new Source(extra,null),a,"不能嵌套");
        assert !b.toDock(new Source(a,"app0"),2);
        assert b.place(new Source(extra,"app5"),0,0)==b.find("app5")&&!extra.folder();
        assert b.complete(icons.keySet());
        Layout l=new Layout();l.accept(b);
        Layout saved=l.copy();
        assert b.fingerprint().equals(saved.board.fingerprint());
        assert b.dockIds().equals(saved.favorites)&&saved.favorites.size()>4;
        for(int mode=0;mode<=COLOR;mode++){
            saved.mode=mode;Board preview=plan(saved,icons,24);
            assert preview.dockIds().equals(b.dockIds())&&preview.inDock("app4").name.equals("常用");
        }
        saved.mode=CATEGORY;
        assert !saved.dockFolder("已满",Arrays.asList("app7","app8"));
        assert saved.dockFolder("工作",Arrays.asList("app5","app6","app7","app8"));
        Board next=plan(saved.copy(),icons,24);
        assert next.dock.size()==4&&next.inDock("app6").ids.size()==4;
        saved.accept(next);saved.stageDock(b.dock);
        Board reset=plan(saved.copy(),icons,24);
        assert reset.dockIds().equals(b.dockIds())&&reset.inDock("app4").name.equals("常用");
        icons.remove("app0");icons.remove("app3");
        Board update=b.reconcile(icons.keySet(),24);
        assert update.complete(icons.keySet())&&update.dock.size()==4&&!update.inDock("app4").folder();
        icons.put("app42","工具");
        update.locked.add(update.pages.size()-1);
        Board addition=update.reconcile(icons.keySet(),24);
        assert addition.pages.size()==update.pages.size()+1&&!addition.locked.contains(addition.pageOf(addition.find("app42")));
        System.out.println("PASS: legacy dock, 4 cells, folder merge, reorder, split, stage, restore, updates and locks");
    }
    private static int stamp;
    private static List<Tile> row(int... widths){
        List<Tile> out=new ArrayList<>();
        for(int width:widths){
            if(width==0){out.add(new Tile("k"+stamp++));continue;}
            Tile f=new Tile("组"+stamp,Arrays.asList("k"+stamp++,"k"+stamp++));out.add(f);
            for(int i=1;i<width;i++){String id="k"+stamp++;f.direct.add(id);out.add(new Tile(id));}
        }
        return out;
    }
    static void blocks()throws Exception{
        Map<String,String> icons=new LinkedHashMap<>();
        for(int i=0;i<6;i++)icons.put("key"+i,"阅读");
        Board old=new Board(8);old.append(new Tile("key0"));
        old.pages.add(Arrays.asList(new Tile("阅读",Arrays.asList("key1","key2")),new Tile("key3"),new Tile("key4"),new Tile("key5")));
        Layout legacy=new Layout();legacy.restore(new JSONObject().put("pairs",false).put("board",old.encode()).toString());
        legacy.recoverGroups(legacy.board,icons,broad);
        assert legacy.board.width(legacy.board.find("key1"))==4;
        icons.put("key5","摄影");
        legacy.restore(new JSONObject().put("pairs",false).put("board",old.encode()).toString());
        legacy.recoverGroups(legacy.board,icons,broad);
        assert legacy.board.width(legacy.board.find("key1"))==1;
        Board mixed=new Board(8);
        mixed.pages.add(row(2,2,3,0));mixed.pages.add(row(0,1,0,1,4));
        Tile head=mixed.pages.get(0).get(0);
        Board.Transfer t=mixed.transfer(head,1,3,false);
        assert t!=null&&t.j==2&&t.m==2&&t.n==2;
        assert mixed.moveBlock(head,1,3,false)&&mixed.pages.get(1).get(2)==head;
        assert mixed.moveBlock(head,0,5,false)&&mixed.pages.get(0).get(6)==head;
        Board full=new Board(8);full.pages.add(row(4,4));full.pages.add(row(2,2,4));
        Tile first=full.pages.get(0).get(0),last=full.pages.get(1).get(4);
        assert full.moveBlock(first,1,2,true)&&full.pages.get(1).get(0)==first&&full.pages.get(0).get(0)==last;
        int checked=0,accepted=0;
        int[][] shapes={{4,4},{2,2,0,0,1,1},{3,0,2,0},{2,1,0,3},{1,0,1,0,1,0,1,0},{4,2},{0,1,1},{1},{3,2,2},{2,2,2,2},{0,0,0,0,0,0,1}};
        for(int[] src:shapes)for(int[] dst:shapes){
            Board base=new Board(8);base.pages.add(row(src));base.pages.add(row(dst));
            Set<String> entries=new HashSet<>(base.entries());String initial=base.fingerprint();
            for(int p=0;p<=2;p++)for(int i=0;i<base.pages.get(0).size();i++)if(base.pages.get(0).get(i).folder())
                for(int j=0;j<=(p==2?0:base.pages.get(p).size());j++)for(boolean insert:new boolean[]{true,false}){
                    Board b=base.copy();Tile source=b.pages.get(0).get(i);
                    Map<Tile,Integer> sizes=new IdentityHashMap<>();
                    for(List<Tile> screen:b.pages)for(Tile tile:screen)if(tile.folder())sizes.put(tile,b.width(tile));
                    Board.Transfer prediction=b.transfer(source,p,j,insert);
                    assert b.fingerprint().equals(initial);
                    boolean moved=b.moveBlock(source,p,j,insert);
                    assert moved==(prediction!=null);
                    if(!moved)assert b.fingerprint().equals(initial);
                    else{
                        accepted++;
                        assert b.complete(entries);
                        assert b.pageOf(source)>=0;
                        for(Tile group:sizes.keySet())assert b.width(group)==sizes.get(group):"severed group "+group.name;
                    }
                    checked++;
                }
        }
        System.out.println("PASS: "+checked+" drop targets, "+accepted+" valid exchanges/insertions with linked shortcuts, no partial moves");
    }
    static void stable(){
        Map<String,String> icons=new LinkedHashMap<>();
        for(int i=0;i<74;i++)icons.put("entry"+i,categories[i%8]);
        for(int style:new int[]{ROWS,PAIRS,MIXED}){
            Layout l=new Layout();l.packing=style;l.homeSize=8;
            l.frequent.addAll(Arrays.asList("entry0","entry8","entry16"));
            Board b=Arrangement.arrange(l,icons,broad,24);
            assert b.complete(icons.keySet());
            for(int round=0;round<4;round++){
                l.accept(b);Board next=Arrangement.arrange(l,icons,broad,24);
                assert b.fingerprint().equals(next.fingerprint()):"repeated preview changed style "+style+"\n"+b.fingerprint()+"\n"+next.fingerprint();
                b=next;
            }
            Board changed=b.copy();Tile f=changed.pages.get(1).get(0);
            assert changed.width(f)>1;
            String inside=f.id();assert changed.swapDirect(f,inside,0);
            l.keepFolderEdits(b,changed);l.accept(changed);
            Board next=Arrangement.arrange(l.copy(),icons,broad,24);
            assert next.find(f.id()).direct.get(0).equals(inside);
        }
        System.out.println("PASS: stable repeat previews and remembered outside icon changes across 3 styles");
    }
    static void colorHome(){
        Map<String,String> icons=apps(60);Arrangement.Data samples=new Arrangement.Data();
        for(int i=0;i<icons.size();i++){
            int tone=i==6||i==18||i==27?40:i%2==0?700:350;
            samples.colors.put("app"+i,new Palette.Tone(tone,500));
        }
        int total=0;
        for(int slots:new int[]{16,24})for(int state=0;state<3;state++)for(boolean folders:new boolean[]{true,false})
            for(int limit=0;limit<=3;limit++){
                Board before=new Board(slots);
                for(int i=0;i<4;i++)before.append(new Tile("app"+i));
                before.pages.add(new ArrayList<>());
                for(int i=4;i<icons.size();i++)before.append(new Tile("app"+i));
                if(state==2)before.locked.add(0);
                Layout l=new Layout();l.accept(before);
                l.mode=COLOR;l.colorFolders=folders;l.firstColor=0;l.homeSize=8;
                l.systemLimit=limit;l.keepHome=state==1;l.frequent.add("app6");
                Board next=Arrangement.plan(l,icons,broad,slots,samples).board;
                assert next.complete(icons.keySet());
                if(state!=0)assert ids(before.pages.get(0)).equals(ids(next.pages.get(0)));
                else{
                    List<String> groups=new ArrayList<>();
                    for(Tile t:next.pages.get(0))if(t.folder()&&Arrays.asList(SYSTEM).contains(t.name))groups.add(t.name);
                    assert groups.equals(Arrays.asList(SYSTEM).subList(0,limit));
                }
                List<Tile> all=new ArrayList<>();
                for(List<Tile> cells:next.pages)all.addAll(cells);
                Tile star=next.find("app6");assert !star.folder();
                if(folders){
                    Tile red=all.get(all.indexOf(star)-1);
                    assert red.folder()&&red.ids.contains("app18")&&red.ids.contains("app27");
                }else assert all.indexOf(star)<all.indexOf(next.find("app18"));
                total++;
            }
        System.out.println("PASS: "+total+" color layouts with 0-3 system folders, marked system apps, locked and retained home screens");
    }
    public static void main(String[] args)throws Exception{
        broad.put("出行","生活服务");broad.put("阅读","阅读学习");broad.put("音乐","影音娱乐");broad.put("摄影","影音娱乐");
        colors();actions();compareModes();matrix();dockFolders();blocks();stable();colorHome();
        System.out.println("PASS: 11 color rotations, 1-99 icon buckets, preferred apps, swaps, locked pages, legacy settings, ordering");
    }
}
