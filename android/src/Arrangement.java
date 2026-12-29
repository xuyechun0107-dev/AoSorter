package com.aosorter.home;

import java.util.*;
import java.text.Collator;
import com.aosorter.home.Board.Tile;
import static com.aosorter.home.Layout.*;

/** Pure planner. The currently displayed layout is an input and never the output buffer. */
final class Arrangement {
    private static final int DENSE=5;
    static final class Data {
        final Map<String,String> names=new HashMap<>();
        final Map<String,Integer> launches=new HashMap<>();
        final Map<String,Palette.Tone> colors=new HashMap<>();
    }
    static final class Result {
        final Board board;
        final boolean tighter;
        final int packing,folded;
        Result(Board b,int packing,boolean changed){
            this(b,packing,changed,0);
        }
        Result(Board b,int packing,boolean changed,int folded){
            board=b;this.packing=packing==DENSE?FOLDERS:packing;tighter=changed;this.folded=folded;
        }
    }
    private final Layout opts;
    private final Map<String,String> details,broad;
    private final Data data;
    private final int capacity,style;
    private final Board out;
    private final Map<Integer,List<Tile>> fixed=new TreeMap<>();
    private final Map<String,String> cats=new LinkedHashMap<>();
    private final Set<String> rest=new LinkedHashSet<>();
    private final Map<Scene,List<String>> dedicated=new LinkedHashMap<>();
    private final List<Tile> customFolders=new ArrayList<>();
    private final List<List<Tile>> overrides=new ArrayList<>();
    private int systemCount,folded,keptDirect;
    private final Comparator<String> usage;
    private final Collator collator=Collator.getInstance(Locale.CHINA);
    private Arrangement(Layout opts,Map<String,String> details,Map<String,String> broad,int cap,Data data,int style){
        this.opts=opts;this.details=details;this.broad=broad;this.data=data;this.capacity=cap;this.style=style;
        out=new Board(cap);
        usage=(a,b)->Integer.compare(data.launches.getOrDefault(b,0),data.launches.getOrDefault(a,0));
        for(String id:details.keySet())cats.put(id,opts.category(id,details,broad));
    }
    static Board arrange(Layout opts,Map<String,String> apps,Map<String,String> broad,int cap){
        return plan(opts,apps,broad,cap,new Data()).board;
    }
    static Result plan(Layout opts,Map<String,String> apps,Map<String,String> broad,int cap,Data data){
        Board normal=new Arrangement(opts,apps,broad,cap,data,opts.packing).build(-1);
        if(!opts.exceeds(normal))return new Result(normal,opts.packing,false);
        // A preserved page consumes a whole screen. It cannot absorb new icons.
        boolean fixedHome=opts.keepHome||opts.frozen(0);
        if((!normal.locked.isEmpty()&&normal.locked.last()>=opts.target)||
                (fixedHome&&opts.target==1)||(normal.titles.size()>=opts.target&&opts.mode!=COLOR))
            return new Result(normal,opts.packing,false);
        boolean groupable=opts.mode!=COLOR&&opts.packing!=FLAT;
        int[] styles=groupable?new int[]{opts.packing,FOLDERS,DENSE}:new int[]{opts.packing};
        Result best=new Result(normal,opts.packing,false);
        for(int i=0;i<styles.length;i++){
            int style=styles[i];
            if(i>0&&(style==opts.packing||style==DENSE&&opts.compact))continue;
            int mostDirect=-1;
            Result partial=null;
            // A target outranks automatic home fillers. Keep explicit pins, folder
            // rules and dedicated pages, then try fewer fillers before changing style.
            int floor=Math.min(cap,opts.pins.size());
            int budget=fixedHome||!groupable?floor:Math.max(floor,Math.min(cap,opts.homeSize));
            while(budget>=floor){
                Arrangement attempt=new Arrangement(opts,apps,broad,cap,data,style);
                Board candidate;
                try{
                    candidate=attempt.build(budget);
                }catch(IllegalArgumentException impossible){
                    // A compact result can leave too few real pages before a lock.
                    if(normal.locked.isEmpty())throw impossible;
                    break;
                }
                if(!opts.exceeds(candidate)){
                    if(attempt.folded==0)return new Result(candidate,style,true);
                    if(attempt.keptDirect>mostDirect){
                        mostDirect=attempt.keptDirect;
                        partial=new Result(candidate,mostDirect==0?FOLDERS:style,true,attempt.folded);
                    }
                }
                if(candidate.pages.size()<best.board.pages.size())best=new Result(candidate,style,true);
                if(budget==floor)break;
                int overflow=-opts.target*cap;
                for(List<Tile> page:candidate.pages)overflow+=page.size();
                budget=Math.max(floor,budget-Math.max(1,overflow));
            }
            if(partial!=null)return partial;
        }
        return best;
    }
    private List<String> stars(Collection<String> source){
        List<String> result=new ArrayList<>();
        for(String id:source)if(opts.frequent.contains(id))result.add(id);
        if(opts.order==2||opts.order==3){
            Comparator<String> alphabet=(a,b)->collator.compare(data.names.getOrDefault(a,a),data.names.getOrDefault(b,b));
            result.sort(opts.order==2?alphabet:alphabet.reversed());
        }else if(opts.order==1){
            result.sort(Comparator.<String>comparingInt(k->data.launches.getOrDefault(k,Integer.MAX_VALUE)));
        }else result.sort(usage);
        if(opts.order==4){
            Map<String,List<String>> grouped=groups(result);result.clear();
            for(List<String> group:grouped.values())result.addAll(group);
        }
        return result;
    }
    private Map<String,List<String>> groups(Collection<String> ids){
        Map<String,List<String>> groups=new LinkedHashMap<>();
        for(String id:ids)groups.computeIfAbsent(cats.get(id),x->new ArrayList<>()).add(id);
        return groups;
    }
    private static List<Tile> copy(List<Tile> page){
        List<Tile> result=new ArrayList<>();
        for(Tile t:page)result.add(t.copy());
        return result;
    }
    private Board local(){
        Board board=opts.board.reconcile(details.keySet(),capacity);
        for(int p=1;p<board.pages.size();p++)if(!board.locked.contains(p)){
            List<Tile> page=board.pages.get(p);
            List<Tile> loose=new ArrayList<>();
            for(Tile t:page)if(!t.folder())loose.add(t);
            loose.sort((a,b)->collator.compare(cats.get(a.id()),cats.get(b.id())));
            int index=0;
            for(int i=0;i<page.size();i++)if(!page.get(i).folder())page.set(i,loose.get(index++));
        }
        board.repairLinks();return board;
    }
    private void reserve(){
        // Free layouts follow the previous desktop for ties. With a screen cap,
        // a compacted folder can come before the very shortcuts it made room for.
        // Reusing that order would rotate the visible groups on every apply.
        // Start those plans from the stable app list, retaining explicit rules below.
        if(opts.board!=null&&opts.target==0){
            // Direct shortcuts were picked before filling each folder. Reading its hidden
            // members first here would rotate the visible apps on every new preview.
            for(List<Tile> page:opts.board.pages)for(Tile t:page){
                for(String id:t.direct)if(details.containsKey(id))rest.add(id);
                for(String id:t.ids)if(details.containsKey(id))rest.add(id);
            }
            for(String id:opts.board.dockIds())if(details.containsKey(id))rest.add(id);
            for(String id:opts.board.shelf)if(details.containsKey(id))rest.add(id);
        }
        rest.addAll(details.keySet());
        for(String id:opts.hidden)if(rest.remove(id))out.shelf.add(id);
        for(Tile t:opts.dockTiles(opts.favorites)){
            t.ids.removeIf(id->!rest.remove(id));
            if(t.ids.isEmpty())continue;
            t.normalize();out.dock.add(t);
        }
        if(out.dock.size()>LIMIT)throw new IllegalArgumentException("底栏最多放四个应用或文件夹");
        if(opts.board!=null)for(int p=0;p<opts.board.pages.size();p++){
            boolean lock=opts.frozen(p);
            if(!lock&&!(p==0&&opts.keepHome))continue;
            List<Tile> row=opts.board.pages.get(p);
            if(row.isEmpty())continue;
            for(Tile t:row)for(String id:t.ids)if(!rest.remove(id))
                throw new IllegalArgumentException("保留页与底栏或回收区冲突，请先解除保留");
            fixed.put(p,row);
            for(Tile tile:row)if(systemCategory(tile.name))systemCount++;
            if(lock)out.locked.add(p);
            if(opts.board.titles.containsKey(p))out.titles.put(p,opts.board.titles.get(p));
        }
        Map<String,Scene> owners=opts.membership(rest,details,broad);
        for(Scene s:opts.scenes)dedicated.put(s,new ArrayList<>());
        for(Iterator<String> it=rest.iterator();it.hasNext();){
            String id=it.next();Scene s=owners.get(id);
            if(s!=null){dedicated.get(s).add(id);it.remove();}
        }
    }
    private void appendFixed(){
        while(fixed.containsKey(out.pages.size()))out.pages.add(copy(fixed.get(out.pages.size())));
    }
    private void page(List<Tile> items,String title){
        if(items.isEmpty())return;
        appendFixed();
        if(!title.isEmpty())out.titles.put(out.pages.size(),title);
        out.pages.add(new ArrayList<>(items));
    }
    private void reserveRules(){
        if(!opts.grouped())return;
        for(Rule r:opts.rules){
            List<String> keys=new ArrayList<>(r.keys);keys.retainAll(rest);
            if(keys.size()<2)continue;
            // A saved shortcut rule may refer to a system group from an older preview.
            if(systemCategory(r.name)){
                if(systemCount>=opts.systemLimit)continue;
                systemCount++;
            }
            rest.removeAll(keys);
            LinkedHashSet<String> preferred=new LinkedHashSet<>(r.direct);preferred.retainAll(keys);
            preferred.addAll(stars(keys));
            List<String> all=new ArrayList<>(keys);all.sort(usage);preferred.addAll(all);
            int n=Math.min(r.outside,keys.size()-2);
            List<String> visible=new ArrayList<>(preferred).subList(0,n);
            keys.removeAll(visible);
            if(n==0)customFolders.add(new Tile(r.name,keys));
            else overrides.add(block(r.name,keys,visible));
        }
    }
    private void systemFolders(List<Tile> home){
        for(String name:SYSTEM){
            if(systemCount>=opts.systemLimit||home.size()>=capacity)break;
            List<String> members=new ArrayList<>();
            for(String id:rest)if(!opts.frequent.contains(id)&&name.equals(opts.detail(id,details)))members.add(id);
            if(members.size()<2)continue;
            home.add(new Tile(name,members));systemCount++;rest.removeAll(members);
        }
    }
    private void fillHome(List<Tile> home,int budget){
        int target=Math.min(capacity,Math.max(home.size(),budget+countFolders(home)));
        if(target==home.size())return;
        List<String> candidates=new ArrayList<>();
        Map<String,Integer> score=new HashMap<>();
        for(List<String> ids:groups(rest).values()){
            int stars=0;
            for(String id:ids)if(opts.frequent.contains(id))stars++;
            int needed=style==PAIRS||style==MIXED&&stars<3?3:5;
            int peers=ids.size()-stars;
            List<String> order=new ArrayList<>(ids);order.sort(usage);
            for(String id:order)if(!opts.frequent.contains(id)){
                int reserve=stars>0?Math.max(2,needed-stars):needed;
                // Only an actually small category gets the small-group priority. Otherwise
                // every preview would pull the last two members of every large folder home.
                int penalty=peers>reserve?1:ids.size()<3&&stars==0?0:peers<=2?5:3;
                if(stars>0&&peers<=reserve)penalty+=8;
                if(opts.manual.containsKey(id))penalty+=3;
                if(style==FLAT||systemCategory(cats.get(id))||opts.mode==FREQUENCY&&data.launches.containsKey(id))penalty=0;
                score.put(id,penalty);candidates.add(id);peers--;
            }
        }
        candidates.sort(Comparator.<String>comparingInt(score::get).thenComparing(usage));
        for(String id:candidates){
            if(home.size()>=target)break;
            home.add(new Tile(id));rest.remove(id);
        }
    }
    private static int countFolders(List<Tile> tiles){
        int n=0;for(Tile t:tiles)if(t.folder())n++;return n;
    }
    private static List<Tile> singles(Collection<String> keys){
        List<Tile> result=new ArrayList<>();for(String key:keys)result.add(new Tile(key));return result;
    }
    private static List<Tile> block(String name,List<String> members,List<String> visible){
        Tile head=new Tile(name,members);head.direct.addAll(visible);
        List<Tile> row=new ArrayList<>();row.add(head);row.addAll(singles(visible));return row;
    }

    private void store(String name,List<String> keys,List<Tile> result){
        int limit=opts.compact||style==DENSE?135:9;
        for(int i=0;i<keys.size();){
            int n=Palette.chunk(keys.size()-i,limit);
            result.add(n==1?new Tile(keys.get(i)):new Tile(name,keys.subList(i,i+n)));
            i+=n;
        }
    }
    private static final class Block {
        final List<Tile> cells;
        final String exclusive;
        Block(List<Tile> items,String exclusive){cells=items;this.exclusive=exclusive;}
    }
    private void fitGroups(List<Block> blocks,List<Tile> tail,int prefix){
        int screens=opts.target-fixed.size();
        for(List<String> scene:dedicated.values())screens-=(scene.size()+capacity-1)/capacity;
        int excess=prefix+tail.size()-screens*capacity;
        for(Block block:blocks)excess+=block.cells.size();
        // Keep explicit folder rules and starred shortcuts intact. Fold complete
        // low-priority groups from the end, leaving the other rows in their style.
        List<Tile> closed=new ArrayList<>();
        for(int i=blocks.size()-1;i>=0&&excess>0;i--){
            List<Tile> cells=blocks.get(i).cells;
            Tile head=cells.get(0);
            if(!head.folder()||head.direct.isEmpty()||overrides.contains(cells)||
                    !Collections.disjoint(head.direct,opts.frequent)||head.ids.size()+head.direct.size()>135)continue;
            List<String> members=new ArrayList<>(head.direct);members.addAll(head.ids);
            closed.add(new Tile(head.name,members));
            blocks.remove(i);excess-=head.direct.size();folded++;
        }
        Collections.reverse(closed);tail.addAll(0,closed);
        for(Block block:blocks)keptDirect+=block.cells.get(0).direct.size();
    }
    private void pack(List<Tile> prefix,boolean fitting){
        List<Block> blocks=new ArrayList<>();
        for(List<Tile> row:overrides)blocks.add(new Block(row,null));
        List<Tile> folders=new ArrayList<>(),single=new ArrayList<>();
        List<String> marked=stars(rest),normal=new ArrayList<>(rest);normal.removeAll(opts.frequent);normal.sort(usage);
        Map<String,List<String>> hot=groups(marked),cold=groups(normal);
        LinkedHashSet<String> names=new LinkedHashSet<>(hot.keySet());
        List<String> more=new ArrayList<>(cold.keySet());
        if(opts.mode==CATEGORY)more.sort(collator::compare);
        names.addAll(more);
        if(style==FLAT&&opts.mode==FREQUENCY){
            single.addAll(singles(marked));single.addAll(singles(normal));names.clear();
        }else if(style==FLAT)single.addAll(singles(marked));
        for(String name:names){
            List<String> stars=new ArrayList<>(hot.getOrDefault(name,Collections.emptyList()));
            List<String> others=new ArrayList<>(cold.getOrDefault(name,Collections.emptyList()));
            int count=stars.size()+others.size();
            if(style==FLAT){single.addAll(singles(others));continue;}
            // Only systemFolders may create an automatic system folder. All
            // remaining system entries stay loose on every page, even when tight.
            if(systemCategory(name)){
                if(style<FOLDERS)single.addAll(singles(stars));
                single.addAll(singles(others));continue;
            }
            if(style>=FOLDERS){
                if("其他".equals(name)&&style!=DENSE&&!opts.compact)single.addAll(singles(others));
                else store(name,others,folders);
                continue;
            }
            if(style==PAIRS||style==MIXED){
                if(count<3){
                    single.addAll(singles(stars));single.addAll(singles(others));
                    continue;
                }
                int direct=style==MIXED&&stars.size()>=3&&count>=5?3:1;
                List<String> keys=new ArrayList<>(stars);keys.addAll(others);
                int end=direct+Palette.chunk(keys.size()-direct,135);
                blocks.add(new Block(block(name,keys.subList(direct,end),keys.subList(0,direct)),null));
                store(name,keys.subList(end,keys.size()),folders);continue;
            }
            if(stars.isEmpty()&&"其他".equals(name)&&!opts.compact){single.addAll(singles(others));continue;}
            if(count<5&&stars.isEmpty()){store(name,others,folders);continue;}
            // Detailed mode keeps extra starred rows on following screens. In compact
            // mode a single category may be repeated without forcing another page.
            do{
                int n=Math.min(3,stars.size()),future=opts.compact?0:(stars.size()-n+2)/3;
                int keep=Math.min(others.size(),2*future);
                int room=others.size()-keep;
                if(room<2||room+n<5&&n==0){
                    if(n==0){store(name,others,folders);others.clear();}
                    else{
                        List<Tile> loose=singles(stars.subList(0,n));
                        if(!opts.compact&&hot.get(name).size()>3)blocks.add(new Block(loose,name));else single.addAll(loose);
                        stars.subList(0,n).clear();
                    }
                    continue;
                }
                List<String> visible=new ArrayList<>(stars.subList(0,n));stars.subList(0,n).clear();
                int extra=Math.min(3-n,room-2);
                visible.addAll(others.subList(0,extra));others.subList(0,extra).clear();
                int inside=Palette.chunk(room-extra,opts.compact?135:9);
                blocks.add(new Block(block(name,others.subList(0,inside),visible),!opts.compact&&n>0?name:null));
                others.subList(0,inside).clear();
                if(opts.compact&&!stars.isEmpty()){single.addAll(singles(stars));stars.clear();}
            }while(!stars.isEmpty());
            store(name,others,folders);
        }
        // Whole rows first, followed by matching half-rows. Preserve stable ordering on ties.
        blocks.sort((a,b)->Integer.compare(b.cells.size(),a.cells.size()));
        List<Tile> tail=new ArrayList<>();
        if(style>=FOLDERS&&style!=FLAT&&opts.mode==FREQUENCY)tail.addAll(singles(marked));
        tail.addAll(folders);tail.addAll(single);
        if(style>=FOLDERS&&style!=FLAT&&opts.mode!=FREQUENCY)tail.addAll(singles(marked));
        tail.addAll(customFolders);
        if(fitting&&style<=MIXED)fitGroups(blocks,tail,prefix.size());
        while(!prefix.isEmpty()||!blocks.isEmpty()||!tail.isEmpty()){
            List<Tile> screen=new ArrayList<>(prefix);prefix=Collections.emptyList();
            Set<String> used=new HashSet<>();
            while(screen.size()<capacity){
                int room=4-screen.size()%4;
                Block next=null;
                for(Block b:blocks)if(b.cells.size()<=room&&(b.exclusive==null||!used.contains(b.exclusive))){
                    next=b;break;
                }
                if(next==null){
                    if(tail.isEmpty())break;
                    screen.add(tail.remove(0));continue;
                }
                if(room==4&&next.cells.size()==3&&!tail.isEmpty())screen.add(tail.remove(0));
                screen.addAll(next.cells);blocks.remove(next);
                if(next.exclusive!=null)used.add(next.exclusive);
            }
            if(screen.isEmpty())throw new IllegalStateException("排版未能前进");
            page(screen,"");
        }
    }
    private void paginate(List<Tile> items,String title){
        for(int i=0;i<items.size();i+=capacity)page(items.subList(i,Math.min(items.size(),i+capacity)),title);
    }
    private void finishLocks(){
        // If a later page is locked, split off real trailing items. Never invent empty pages.
        while(!fixed.isEmpty()&&out.pages.size()<=Collections.max(fixed.keySet())){
            appendFixed();
            if(out.pages.size()>Collections.max(fixed.keySet()))return;
            boolean split=false;
            for(int i=out.pages.size()-1;i>=0;i--){
                if(fixed.containsKey(i))continue;
                List<Tile> row=out.pages.get(i);
                if(row.size()<2)continue;
                int j=row.size()-1;
                for(int k=Math.max(0,j-3);k<j;k++)if(k+out.width(row.get(k))>j){j=k;break;}
                if(j==0||i==0&&row.subList(j,row.size()).stream().anyMatch(t->opts.pins.contains(t.id())))continue;
                List<Tile> tail=new ArrayList<>(row.subList(j,row.size()));row.subList(j,row.size()).clear();
                page(tail,out.titles.getOrDefault(i,""));split=true;break;
            }
            if(!split)throw new IllegalArgumentException("无法保留锁定页码，请减少收纳或解锁靠后的页面");
        }
    }
    private Board build(int budget){
        if(opts.mode==LOCAL&&opts.board!=null)return local();
        reserve();
        List<Tile> home=new ArrayList<>();
        if(!fixed.containsKey(0))for(String id:opts.pins)if(rest.remove(id))home.add(new Tile(id));
        if(home.size()>capacity)throw new IllegalArgumentException("首屏最多可指定 "+capacity+" 个应用");
        reserveRules();
        if(!fixed.containsKey(0))systemFolders(home);
        if(opts.mode==COLOR){
            List<Tile> colors=Palette.arrange(rest,data.colors,opts.firstColor,opts.colorFolders,opts.frequent);
            if(!fixed.containsKey(0)){
                int count=Math.max(0,Math.min(capacity,(budget<0?opts.homeSize:capacity)+countFolders(home))-home.size());
                int take=Math.min(count,colors.size());
                home.addAll(colors.subList(0,take));colors.subList(0,take).clear();
                page(home,"");
            }
            paginate(colors,"色彩渐变");
        }else{
            if(!fixed.containsKey(0))fillHome(home,budget<0?opts.homeSize:budget);
            if(budget<0)page(home,"");
            pack(budget<0?Collections.emptyList():home,budget>=0);
        }
        for(Map.Entry<Scene,List<String>> e:dedicated.entrySet()){
            List<String> ids=e.getValue();
            if(opts.mode==COLOR){
                paginate(Palette.arrange(ids,data.colors,opts.firstColor,false,opts.frequent),e.getKey().name);
            }else{
                List<String> ranked=stars(ids);ids.removeAll(opts.frequent);ids.sort(usage);ranked.addAll(ids);
                paginate(singles(ranked),e.getKey().name);
            }
        }
        finishLocks();out.ensurePage();out.repairLinks();
        if(!out.complete(details.keySet()))throw new IllegalArgumentException("应用列表有变化，请重新预览");
        return out;
    }
}
