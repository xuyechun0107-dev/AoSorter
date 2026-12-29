package com.aosorter.home;

import java.util.*;
import com.aosorter.home.Board.Tile;
import static com.aosorter.home.Layout.*;

/** Check every screen, including the fallback packing, rather than just the first screen. */
public class ConstraintTest {
    static final Map<String,String> broad=new LinkedHashMap<>();
    static final Arrangement.Data data=new Arrangement.Data();
    static Map<String,String> sample(int groups,int count,int systemCount){
        Map<String,String> apps=new LinkedHashMap<>();
        for(int g=0;g<groups;g++)for(int k=0;k<count;k++)
            apps.put("g"+g+"-"+k,"类别"+g);
        for(int i=0;i<3;i++)for(int k=0;k<systemCount;k++)
            apps.put("s"+i+"-"+k,SYSTEM[i]);
        for(String id:apps.keySet())data.colors.put(id,new Palette.Tone(700,500));
        return apps;
    }
    static Board preview(Layout l,Map<String,String> apps){
        String before=l.snapshot();
        Board b=Arrangement.plan(l,apps,broad,PAGE_SIZE,data).board;
        assert b.complete(apps.keySet()):"lost, hidden or duplicated entries";
        assert b.shelf.equals(l.hidden)&&b.dockIds().equals(l.favorites);
        assert before.equals(l.snapshot()):"preview changed saved layout";
        int system=0;
        for(List<Tile> page:b.pages)for(int i=0;i<page.size();i++){
            Tile t=page.get(i);
            if(Arrays.asList(SYSTEM).contains(t.name))system++;
            assert b.width(t)==1+t.direct.size()&&i%4+b.width(t)<=4:"broken shortcut group";
        }
        assert system<=l.systemLimit:"system folders "+system+" > "+l.systemLimit;
        return b;
    }
    static void reproduction(){
        Map<String,String> apps=sample(6,7,3);
        Layout l=new Layout();l.compact=true;l.packing=PAIRS;l.homeSize=12;l.target=1;
        Board b=Arrangement.plan(l,apps,broad,PAGE_SIZE,data).board;
        int folders=0;
        for(List<Tile> page:b.pages)for(Tile t:page)if(Arrays.asList(SYSTEM).contains(t.name))folders++;
        System.out.println("51 entries, 12 home, paired, <=1 screen, zero system folders: "+b.pages.size()+" screens, "+folders+" system folders");
        assert b.pages.size()==1&&folders==0:"target or system cap ignored";
        preview(l,apps);
        l.target=0;
        assert preview(l,apps).pages.get(0).size()==12;
    }
    static int groups(Board b){
        int count=0;
        for(List<Tile> page:b.pages)for(Tile t:page)if(systemCategory(t.name))count++;
        return count;
    }
    static void screens(){
        int runs=0;
        for(int compact=0;compact<2;compact++)for(int mode=0;mode<=FREQUENCY;mode++)
            for(int style=ROWS;style<=FLAT;style++)for(int limit=0;limit<=3;limit++)
            for(int max=0;max<=3;max++)for(int size:new int[]{1,8,12,24}){
                Layout l=new Layout();
                l.compact=compact==1;l.mode=mode;l.packing=style;l.target=max;l.systemLimit=limit;l.homeSize=size;
                Map<String,String> icons=sample(6,7,3);
                l.pins.add("g1-0");
                l.frequent.add("s0-1");l.frequent.add("g4-2");
                Board b=preview(l,icons);
                assert groups(b)==limit:"system quota "+groups(b)+" vs "+limit;
                assert b.pageOf(b.find("g1-0"))==0&&!b.find("g1-0").folder();
                assert !b.find("s0-1").folder():"starred system entry buried";
                if(max>0&&style!=FLAT)assert !l.exceeds(b):"could fit "+l.snapshot()+"\n"+b.fingerprint();
                if(max==1&&style==FLAT)assert l.exceeds(b):"flat must not bury applications";
                if(max==0)assert b.pages.get(0).size()==Math.min(PAGE_SIZE,size+limit);
                if(limit==0)for(String id:icons.keySet())if(id.startsWith("s"))assert !b.find(id).folder();
                l.accept(b);
                Layout restored=l.copy();
                assert restored.target==max&&restored.systemLimit==limit&&restored.homeSize==size;
                assert restored.board.fingerprint().equals(b.fingerprint());
                Board next=preview(restored,icons);
                if(max>0)assert b.fingerprint().equals(next.fingerprint()):
                        "repeat drift: "+mode+" "+style+" "+limit+" "+size+"\n"+b.fingerprint()+"\n"+next.fingerprint();
                runs++;
            }
        System.out.println("PASS: "+runs+" all-screen checks for 2 category modes x 2 levels x 5 styles x 4 system limits x 4 screen limits x 4 first-page counts");
    }
    static void constraints(){
        Layout l=new Layout();l.target=1;l.homeSize=24;l.packing=PAIRS;
        Map<String,String> icons=sample(7,6,3);
        l.pins.add("g0-0");
        l.hidden.add("g3-5");
        l.dockFolder("底栏组",Arrays.asList("g2-0","g2-1","g2-2"));
        l.setRule("我的办公",3,Arrays.asList("g1-0","g1-1","g1-2","g1-3","g1-4"),Arrays.asList("g1-4","g1-3","g1-2"));
        Board b=preview(l,icons);
        assert !l.exceeds(b);
        assert b.dock.size()==1&&b.dock.get(0).folder()&&b.dock.get(0).name.equals("底栏组");
        assert b.find("g1-0").name.equals("我的办公")&&b.width(b.find("g1-0"))==4;
        assert b.pages.get(0).get(0).id().equals("g0-0");
        l.accept(b);l=l.copy();
        assert !l.exceeds(preview(l,icons));
        Layout.Scene scene=new Layout.Scene("类别5",false);l.scenes.add(scene);
        Board withScene=preview(l,icons);
        assert l.exceeds(withScene)&&withScene.titles.containsValue(scene.name);
        l.target=2;withScene=preview(l,icons);
        assert withScene.pages.size()==2&&scene.name.equals(withScene.titles.get(1));
        l.scenes.clear();l.target=1;
        Board old=new Board(PAGE_SIZE);for(String key:icons.keySet())old.append(new Tile(key));
        l.accept(old);l.keepHome=true;
        Board retained=preview(l,icons);
        assert retained.pages.get(0).size()==PAGE_SIZE&&l.exceeds(retained);
        l.keepHome=false;l.board.locked.add(1);
        Board locked=preview(l,icons);
        assert l.exceeds(locked)&&locked.locked.contains(1);
        l.mode=LOCAL;assert !l.exceeds(preview(l,icons));
        l=new Layout();l.target=1;
        for(int i=0;i<PAGE_SIZE;i++)l.pins.add("g"+(i/6)+"-"+i%6);
        Board full=preview(l,icons);
        assert l.exceeds(full);
        for(String key:l.pins)assert full.pageOf(full.find(key))==0&&!full.find(key).folder();
        Map<String,String> manySystem=sample(0,0,9);
        l=new Layout();l.target=1;l.packing=FOLDERS;
        assert l.exceeds(preview(l,manySystem));
        l.systemLimit=1;
        assert !l.exceeds(preview(l,manySystem));
        l.setRule(SYSTEM[1],1,Arrays.asList("s1-0","s1-1","s1-2"),Collections.singleton("s1-0"));
        l.systemLimit=0;l.target=2;l.packing=PAIRS;
        assert groups(preview(l,manySystem))==0;
        System.out.println("PASS: pins, overflow, retained and locked pages, scene budget, custom folder, stale system rule, dock and shelf");
    }
    static void keepVisibleGroups(){
        Layout l=new Layout();l.packing=ROWS;l.target=1;l.homeSize=12;
        Map<String,String> icons=sample(7,6,3);
        l.frequent.add("g0-3");l.frequent.add("g0-4");
        Arrangement.Result r=Arrangement.plan(l,icons,broad,PAGE_SIZE,data);
        Board b=preview(l,icons);
        assert b.pages.size()==1&&r.packing==ROWS&&r.folded>0;
        int direct=0;
        for(Tile t:b.pages.get(0))if(t.folder()&&!t.direct.isEmpty()){
            assert b.width(t)==4;
            direct++;
        }
        assert direct>=2:"too many groups closed "+b.fingerprint();
        assert !b.find("g0-3").folder()&&!b.find("g0-4").folder();
        l.accept(b);
        assert preview(l.copy(),icons).fingerprint().equals(b.fingerprint());
        l.packing=PAIRS;
        b=preview(l,icons);
        assert b.pages.size()==1;
        assert b.pages.get(0).stream().anyMatch(t->t.direct.size()==1);
        System.out.println("PASS: partially folded rows preserve "+direct+" complete rows, paired groups and marked shortcuts");
    }
    static void colors(){
        Map<String,String> icons=sample(5,8,2);
        for(int i=0;i<5;i++)for(int k=0;k<8;k++)data.colors.put("g"+i+"-"+k,new Palette.Tone(new int[]{40,120,200,350,500}[i],500));
        for(int start=0;start<5;start++)for(int limit=0;limit<=3;limit++)for(int target=1;target<=3;target++){
            Layout l=new Layout();l.mode=COLOR;l.homeSize=3;l.firstColor=start;l.systemLimit=limit;l.target=target;
            Board flat=preview(l,icons);
            assert groups(flat)==limit;
            assert l.exceeds(flat)==(target==1);
            l.colorFolders=true;
            Board colored=preview(l,icons);
            assert groups(colored)==limit&&!l.exceeds(colored);
            for(List<Tile> page:colored.pages)for(Tile t:page)if(!systemCategory(t.name))assert t.ids.size()<=9;
            assert data.colors.get(colored.pages.get(0).get(limit).id()).band==start;
        }
        System.out.println("PASS: 120 color screen limits including flat and grouped, 5 starting bands, 0-3 system folders");
    }
    static void sparseHome(){
        // A small collection can have additional ungrouped icons on the only
        // available screen. The automatic home count must not hide any of them.
        Map<String,String> apps=new LinkedHashMap<>();
        Layout l=new Layout();l.homeSize=12;l.compact=true;l.target=1;
        for(int i=0;i<5;i++){apps.put("p"+i,"固定");l.pins.add("p"+i);}
        for(int i=0;i<12;i++){
            apps.put("s"+i,SYSTEM[0]);apps.put("h"+i,"回收");l.hidden.add("h"+i);
        }
        for(int i=0;i<4;i++){apps.put("d"+i,"底栏");l.favorites.add("d"+i);}
        for(int i=0;i<5;i++)apps.put("c"+i,i<3?"分类甲":"分类乙");
        l.frequent.add("s0");l.frequent.add("s1");
        Board rows=preview(l,apps);
        assert rows.pages.size()==1&&rows.pages.get(0).size()==19;
        assert rows.pages.get(0).stream().filter(t->!t.folder()).count()==17;
        for(String pin:l.pins)assert rows.pageOf(rows.find(pin))==0&&!rows.find(pin).folder();
        l.packing=PAIRS;
        Board pairs=preview(l,apps);
        assert pairs.pages.size()==1&&pairs.pages.get(0).size()==21;
        assert pairs.pages.get(0).stream().filter(Tile::folder).count()==1;
        l.packing=ROWS;
        assert rows.fingerprint().equals(preview(l,apps).fingerprint());
        l.target=2;
        Board separate=preview(l,apps);
        assert separate.pages.size()==2&&separate.pages.get(0).size()==12;
        l.systemLimit=1;
        Board grouped=preview(l,apps);
        assert groups(grouped)==1;
        l.accept(grouped);l=l.copy();l.systemLimit=0;
        assert separate.fingerprint().equals(preview(l,apps).fingerprint());
        System.out.println("PASS: 12 requested, 17 loose and 2 folders on one screen, stable 19/21/19, 12 on two screens, system cap reset after save");
    }
    static void flatBoundaries(){
        int checks=0;
        for(int limit:new int[]{1,2,3,15})for(int delta=-1;delta<=1;delta++)
            for(int mode:new int[]{CATEGORY,FREQUENCY,COLOR})for(int home:new int[]{1,12,24}){
                Layout l=new Layout();l.mode=mode;l.packing=FLAT;l.homeSize=home;l.target=limit;
                int count=limit*PAGE_SIZE+delta;
                Map<String,String> apps=sample(1,count,0);
                Board b=preview(l,apps);
                assert b.pages.size()==(count+PAGE_SIZE-1)/PAGE_SIZE;
                assert l.exceeds(b)==(delta>0);
                for(List<Tile> p:b.pages)for(Tile tile:p)assert !tile.folder();
                checks++;
            }
        System.out.println("PASS: "+checks+" flat boundaries at 24, 48, 72 and 360 positions, including one under and one over");
    }
    public static void main(String[] args){
        sparseHome();flatBoundaries();
        keepVisibleGroups();colors();
        screens();constraints();
        reproduction();
    }
}
