package com.aosorter.home;
import java.nio.file.*;
import java.util.*;
import org.json.*;
public class PlanTest {
    public static void main(String[] args)throws Exception{
        Layout model=new Layout();
        model.restore("{\"dock\":[\"d\"],\"groups\":{\"e\":\"自定义\"}}");
        assert !model.compact && model.favorites.contains("d");
        JSONObject raw=new JSONObject(new String(Files.readAllBytes(Paths.get("assets/compact.json")),"UTF-8"));
        Map<String,String> broad=new LinkedHashMap<>();
        for(Iterator<String> it=raw.keys();it.hasNext();){String key=it.next();broad.put(key,raw.getString(key));}
        Map<String,String> apps=new LinkedHashMap<>();
        for(String id:"a b c d e f g".split(" "))apps.put(id,"影音");
        apps.put("b","摄影");apps.put("g","游戏");
        Board detail=Arrangement.arrange(model,apps,broad,24);
        assert detail.complete(apps.keySet());
        assert model.category("e",apps,broad).equals("自定义");
        String original=model.snapshot();
        model.compact=true;
        assert model.mark("a",false,2);
        assert model.mark("f",true,2);
        assert model.mark("c",true,2);
        assert !model.mark("a",true,2);
        Board plan=Arrangement.arrange(model,apps,broad,24);
        assert plan.pages.get(0).get(0).id().equals("f")&&plan.pages.get(0).get(1).id().equals("c")&&plan.find("a")!=null;
        assert model.category("b",apps,broad).equals("影音娱乐")&&model.category("g",apps,broad).equals("影音娱乐");
        assert model.category("e",apps,broad).equals("自定义");
        assert model.mark("c",false,2);
        assert !model.pins.contains("c")&&model.frequent.contains("c");
        assert model.mark("c",false,2)&&!model.frequent.contains("c");
        Layout copy=new Layout();copy.restore(model.snapshot());
        assert copy.compact && copy.pins.equals(model.pins)&&copy.frequent.equals(model.frequent);
        model.restore(original);
        assert model.pins.isEmpty()&&model.frequent.isEmpty()&&!model.compact;
        assert Arrangement.arrange(model,apps,broad,24).encode().toString().equals(detail.encode().toString());
        int max=Layout.PAGE_SIZE;
        assert max==24&&Layout.HOME_ROWS==6&&Layout.COLUMNS==4;
        Map<String,String> sample=new LinkedHashMap<>();
        for(int i=0;i<24;i++)sample.put("icon"+i,"工具");
        Layout fresh=new Layout();fresh.restore("{}");
        Board six=Arrangement.arrange(fresh,sample,broad,max);
        assert fresh.homeSize==24&&six.pages.size()==1&&six.pages.get(0).size()==24;
        Layout legacy=new Layout();legacy.restore("{\"homeSize\":12}");
        Board small=new Board(16);
        for(String id:sample.keySet())small.append(new Board.Tile(id));
        small.locked.add(1);legacy.accept(small);
        Layout loaded=new Layout();loaded.restore(legacy.snapshot());
        loaded.accept(loaded.board.reconcile(sample.keySet(),max));
        assert loaded.homeSize==12&&loaded.board.capacity==24;
        assert loaded.board.pages.size()==2&&loaded.board.pages.get(0).size()==16&&loaded.frozen(1);
        assert loaded.board.entries().equals(small.entries())&&loaded.board.complete(sample.keySet());
        for(int i=0;i<200;i++){
            String id="x"+i;apps.put(id,"办公");
            assert model.mark(id,true,max)==(i<max);
            if(i>=max)model.mark(id,false,max);
        }
        Board full=Arrangement.arrange(model,apps,broad,max);
        List<String> ids=full.entries();
        assert full.complete(apps.keySet());
        for(String key:model.pins)assert full.pageOf(full.find(key))==0;
        System.out.println("Plan PASS: legacy data, mode switch, priorities, undo, "+max+" first-page slots, "+ids.size()+" entries, no loss or duplication");
    }
}
