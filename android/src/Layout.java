package com.aosorter.home;

import java.util.*;
import org.json.*;

final class Layout {
    static final int LIMIT=4;
    static final int COLUMNS=4, HOME_ROWS=6, PAGE_SIZE=COLUMNS*HOME_ROWS;
    static final int CATEGORY=0,FREQUENCY=1,LOCAL=2,COLOR=3;
    static final int ROWS=0,PAIRS=1,MIXED=2,FOLDERS=3,FLAT=4;
    static final String[] MODES={"分区整理","常用优先","保留页面","色彩渐变"};
    static final String[] STYLES={"左夹右三","双类并排","按常用混排","同类放入夹","全部平铺"};
    static final String[] ORDERS={"频率从高到低","频率从低到高","首字母 A → Z","首字母 Z → A","同类连排"};
    static final String[] SYSTEM={"系统工具","系统生活","系统服务"};
    final Map<String,String> manual=new LinkedHashMap<>();
    final List<String> favorites=new ArrayList<>();
    // Keep all member IDs for marking. The board preserves the four physical cells.
    final LinkedHashSet<String> pins=new LinkedHashSet<>(),frequent=new LinkedHashSet<>();
    boolean compact,keepHome,colorFolders;
    int homeSize=PAGE_SIZE,mode,packing,order,target,systemLimit,firstColor=-1;
    final List<Scene> scenes=new ArrayList<>();
    final List<Rule> rules=new ArrayList<>();
    final LinkedHashSet<String> hidden=new LinkedHashSet<>();
    final Set<String> custom=new LinkedHashSet<>();
    static final class Scene {
        final String name;
        final boolean custom;
        final Set<String> include=new LinkedHashSet<>(),exclude=new LinkedHashSet<>();
        Scene(String name,boolean custom){this.name=name;this.custom=custom;}
        boolean broad(Map<String,String> groups){
            return !custom&&groups.containsValue(name)&&!groups.containsKey(name);
        }
        JSONObject encode()throws JSONException{
            return new JSONObject().put("name",name).put("custom",custom)
                .put("include",new JSONArray(include)).put("exclude",new JSONArray(exclude));
        }
    }
    static final class Rule {
        String name;
        int outside;
        final List<String> keys=new ArrayList<>(),direct=new ArrayList<>();
        Rule(String label,int n,Collection<String> ids,Collection<String> visible){
            name=label;outside=n;
            keys.addAll(new LinkedHashSet<>(ids));
            direct.addAll(new LinkedHashSet<>(visible));direct.retainAll(keys);
        }
        JSONObject encode()throws JSONException{
            return new JSONObject().put("name",name).put("outside",outside)
                .put("keys",new JSONArray(keys)).put("direct",new JSONArray(direct));
        }
    }
    Board board;
    // The staged dock can change without mutating the source page order or the original preview.
    private Board dockDraft;
    private boolean legacyGroups;
    boolean grouped(){return mode<=FREQUENCY&&packing<=MIXED;}
    boolean exceeds(Board b){return mode!=LOCAL&&target>0&&b.pages.size()>target;}
    static boolean systemCategory(String name){
        for(String category:SYSTEM)if(category.equals(name))return true;
        return false;
    }
    boolean frozen(int index){return board!=null&&board.locked.contains(index);}
    boolean protectedApp(String id){
        if(board==null)return false;
        int page=board.pageOf(board.find(id));
        return page>=0&&(frozen(page)||page==0&&(keepHome||mode==LOCAL));
    }
    String detail(String id,Map<String,String> details){
        return manual.getOrDefault(id,details.getOrDefault(id,"其他"));
    }
    String category(String id,Map<String,String> details,Map<String,String> broad){
        String detail=detail(id,details);
        return compact&&!custom.contains(detail)?broad.getOrDefault(detail,detail):detail;
    }
    // Keep only explicit exceptions. Moving an app to a new category updates all automatic pages.
    Map<String,Scene> membership(Collection<String> ids,Map<String,String> details,Map<String,String> broad){
        Map<String,Scene> result=new LinkedHashMap<>();
        Set<String> free=new LinkedHashSet<>(ids);
        free.removeAll(hidden);free.removeAll(favorites);
        if(!keepHome&&!frozen(0))free.removeAll(pins);
        if(board!=null)for(int i=0;i<board.pages.size();i++)if(frozen(i)||keepHome&&i==0)
            for(Board.Tile t:board.pages.get(i))free.removeAll(t.ids);
        for(Scene s:scenes)for(String id:s.include)if(free.remove(id))result.put(id,s);
        List<Scene> byPriority=new ArrayList<>(scenes);
        byPriority.sort(Comparator.comparing(s->s.broad(broad)));
        for(Scene s:byPriority){
            boolean wide=s.broad(broad);
            for(Iterator<String> it=free.iterator();it.hasNext();){
                String id=it.next(),cat=detail(id,details);
                if(!s.exclude.contains(id)&&s.name.equals(wide?broad.getOrDefault(cat,cat):cat)){
                    result.put(id,s);it.remove();
                }
            }
        }
        return result;
    }
    void assign(Scene scene,String id,boolean on){
        if(on){
            for(Scene s:scenes)s.include.remove(id);
            pins.remove(id);scene.include.add(id);scene.exclude.remove(id);
            if(scene.custom){manual.put(id,scene.name);custom.add(scene.name);}
        }else{scene.include.remove(id);scene.exclude.add(id);}
    }
    Rule ruleFor(Collection<String> ids){
        for(Rule rule:rules)if(!ids.isEmpty()&&rule.keys.containsAll(ids))return rule;
        return null;
    }
    void setRule(String label,int outside,Collection<String> ids,Collection<String> direct){
        rules.removeIf(r->!Collections.disjoint(r.keys,ids));
        if(outside>=0&&ids.size()>=2)rules.add(new Rule(label,outside,ids,direct));
    }
    void syncRules(){
        if(board==null||!grouped())return;
        for(List<Board.Tile> page:board.pages)for(Board.Tile tile:page)if(tile.folder()){
            Rule r=ruleFor(tile.ids);
            if(r==null)continue;
            r.name=tile.name;
            if(!tile.direct.isEmpty()&&r.keys.containsAll(tile.direct)){
                r.direct.clear();r.direct.addAll(tile.direct);
            }
        }
    }
    void keepFolderEdits(Board previous,Board next){
        if(previous==null||next==null||!grouped())return;
        for(List<Board.Tile> page:next.pages)for(Board.Tile head:page)if(head.folder()){
            Set<String> members=new LinkedHashSet<>(head.ids);members.addAll(head.direct);
            for(String id:head.ids){
                Board.Tile old=previous.find(id);
                if(old==null||!old.folder())continue;
                Set<String> prior=new HashSet<>(old.ids);prior.addAll(old.direct);
                if(members.equals(prior)&&(!old.name.equals(head.name)||!old.direct.equals(head.direct)))
                    setRule(head.name,head.direct.size(),members,head.direct);
                break;
            }
        }
    }
    Layout copy(){
        Layout l=new Layout();
        try{l.restore(snapshot());}catch(JSONException e){throw new IllegalStateException(e);}
        return l;
    }
    void accept(Board b){
        board=b;dockDraft=null;
        hidden.clear();hidden.addAll(b.shelf);
        favorites.clear();
        favorites.addAll(b.dockIds());
        frequent.removeAll(favorites);
        pins.removeAll(favorites);
        pins.removeAll(hidden);frequent.removeAll(hidden);
    }
    // 0.1.5 stored real folder contents but no link to the neighbouring shortcuts.
    // Recover only intact category rows. Never infer links for hand-made mixed folders.
    void recoverGroups(Board b,Map<String,String> details,Map<String,String> broad){
        if(!legacyGroups)return;
        legacyGroups=false;
        int width=packing==PAIRS?2:4;
        for(int page=1;page<b.pages.size();page++){
            List<Board.Tile> row=b.pages.get(page);
            for(int i=0;i+width<=row.size();i+=width){
                Board.Tile head=row.get(i);
                if(!head.folder()||!head.direct.isEmpty())continue;
                List<String> group=new ArrayList<>(head.ids);
                boolean matches=true;
                for(int j=i+1;j<i+width;j++){
                    if(row.get(j).folder()){matches=false;break;}
                    group.add(row.get(j).id());
                }
                for(String id:group){
                    String cat=category(id,details,broad);
                    if(!head.name.equals(cat)&&!(cat.equals("系统工具")&&head.name.equals("工具"))){
                        matches=false;break;
                    }
                }
                if(matches)for(int j=1;j<width;j++)head.direct.add(row.get(i+j).id());
            }
        }
    }

    List<Board.Tile> dockTiles(Collection<String> selected){
        List<Board.Tile> result=new ArrayList<>();
        Set<String> free=new LinkedHashSet<>(selected);
        Board source=dockDraft==null?board:dockDraft;
        for(String id:selected)if(free.contains(id)){
            Board.Tile old=source==null?null:source.inDock(id);
            Board.Tile t=old==null?new Board.Tile(id):old.copy();
            t.ids.removeIf(k->!free.remove(k));t.normalize();result.add(t);
        }
        return result;
    }
    void stageDock(Collection<Board.Tile> items){
        if(items.size()>LIMIT)throw new IllegalArgumentException("底栏最多放四项");
        Board staged=new Board(4);
        for(Board.Tile item:items){
            Board.Tile copy=item.copy();copy.direct.clear();copy.normalize();
            if(!copy.ids.isEmpty())staged.dock.add(copy);
        }
        dockDraft=staged;favorites.clear();favorites.addAll(staged.dockIds());
        pins.removeAll(favorites);frequent.removeAll(favorites);hidden.removeAll(favorites);
    }
    boolean dockFolder(String label,Collection<String> items){
        Set<String> members=new LinkedHashSet<>(items);
        if(members.size()<2||members.stream().anyMatch(this::protectedApp))return false;
        List<String> keep=new ArrayList<>(favorites);keep.removeAll(members);
        List<Board.Tile> cells=dockTiles(keep);
        if(cells.size()>=LIMIT)return false;
        cells.add(new Board.Tile(label,members));stageDock(cells);return true;
    }
    String snapshot(){
        try{
            JSONArray pages=new JSONArray(),bindings=new JSONArray();
            for(Scene s:scenes)pages.put(s.encode());
            for(Rule r:rules)bindings.put(r.encode());
            return new JSONObject().put("groups",new JSONObject(manual)).put("dock",new JSONArray(favorites))
                .put("pins",new JSONArray(pins)).put("frequent",new JSONArray(frequent)).put("compact",compact)
                .put("packing",packing).put("homeSize",homeSize).put("mode",mode).put("order",order)
                .put("keepHome",keepHome).put("target",target).put("systemLimit",systemLimit)
                .put("firstColor",firstColor).put("colorFolders",colorFolders)
                .put("scenes",pages).put("rules",bindings).put("hidden",new JSONArray(hidden))
                .put("dockDraft",dockDraft==null?null:dockDraft.encode())
                .put("custom",new JSONArray(custom)).put("board",board==null?null:board.encode()).toString();}
        catch(JSONException e){throw new IllegalStateException(e);}
    }
    void restore(String raw) throws JSONException {
        manual.clear();favorites.clear();
        JSONObject obj=new JSONObject(raw),groups=obj.optJSONObject("groups");
        if(groups!=null)for(Iterator<String> it=groups.keys();it.hasNext();){
            String key=it.next();manual.put(key,groups.getString(key));
        }
        compact=obj.optBoolean("compact",false);
        packing=clamp(obj.optInt("packing",obj.optBoolean("pairs",false)?PAIRS:ROWS),0,FLAT);
        legacyGroups=obj.has("pairs")&&!obj.has("packing");
        homeSize=clamp(obj.optInt("homeSize",PAGE_SIZE),1,PAGE_SIZE);
        mode=clamp(obj.optInt("mode"),0,COLOR);
        order=clamp(obj.optInt("order"),0,ORDERS.length-1);
        target=clamp(obj.optInt("target"),0,15);
        systemLimit=clamp(obj.optInt("systemLimit"),0,3);
        firstColor=clamp(obj.optInt("firstColor",-1),-1,10);
        colorFolders=obj.optBoolean("colorFolders");keepHome=obj.optBoolean("keepHome");
        readList(obj,"custom",custom);readList(obj,"hidden",hidden);
        scenes.clear();rules.clear();
        JSONArray pages=obj.optJSONArray("scenes"),bindings=obj.optJSONArray("rules");
        if(pages!=null)for(int i=0;i<pages.length();i++){
            JSONObject p=pages.getJSONObject(i);
            Scene scene=new Scene(p.getString("name"),p.optBoolean("custom"));
            readList(p,"include",scene.include);readList(p,"exclude",scene.exclude);
            scenes.add(scene);
        }
        if(bindings!=null)for(int i=0;i<bindings.length();i++){
            JSONObject f=bindings.getJSONObject(i);
            List<String> keys=new ArrayList<>(),direct=new ArrayList<>();
            readList(f,"keys",keys);readList(f,"direct",direct);
            setRule(f.getString("name"),clamp(f.optInt("outside"),0,3),keys,direct);
        }
        readList(obj,"dock",favorites);
        readList(obj,"pins",pins);
        readList(obj,"frequent",frequent);
        frequent.removeAll(pins);
        pins.removeAll(favorites);frequent.removeAll(favorites);
        board=obj.optJSONObject("board")==null?null:Board.decode(obj.getJSONObject("board"));
        dockDraft=obj.optJSONObject("dockDraft")==null?null:Board.decode(obj.getJSONObject("dockDraft"));
    }
    static int clamp(int n,int low,int high){return Math.min(high,Math.max(low,n));}
    private static void readList(JSONObject obj,String key,Collection<String> out) throws JSONException {
        out.clear();
        JSONArray a=obj.optJSONArray(key);
        if(a!=null)for(int i=0;i<a.length();i++)out.add(a.getString(i));
    }
    boolean mark(String id,boolean first,int capacity){
        Set<String> target=first?pins:frequent;
        if(target.remove(id))return true;
        if(first&&pins.size()>=capacity)return false;
        (first?frequent:pins).remove(id);
        target.add(id);
        return true;
    }
    String group(String id,String auto){
        String name=manual.get(id);
        return name==null?auto:name;
    }
    void move(Collection<String> ids,String folder){
        for(String id:ids){
            if(folder==null)manual.remove(id);
            else manual.put(id,folder);
        }
    }
    boolean toggle(Collection<String> ids){
        if(favorites.containsAll(ids)){favorites.removeAll(ids);return true;}
        Set<String> all=new LinkedHashSet<>(favorites);
        all.addAll(ids);
        if(dockTiles(all).size()>LIMIT)return false;
        favorites.clear();
        favorites.addAll(all);
        return true;
    }
    void retain(Set<String> installed){
        hidden.retainAll(installed);
        for(Scene s:scenes){s.include.retainAll(installed);s.exclude.retainAll(installed);}
        for(Rule r:rules){r.keys.retainAll(installed);r.direct.retainAll(installed);}
        rules.removeIf(r->r.keys.size()<2);
        pins.retainAll(installed);frequent.retainAll(installed);
        favorites.retainAll(installed);
        manual.keySet().retainAll(installed);
    }
}
