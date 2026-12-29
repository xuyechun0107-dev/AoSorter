package com.aosorter.home;

import org.json.*;
import java.util.*;

/** Every launcher activity has exactly one home, including the reversible shelf. */
final class Board {
    static final class Tile {
        String name;
        final ArrayList<String> ids=new ArrayList<>();
        // Identity bindings prevent a stale count from swallowing the next unrelated shortcut.
        final ArrayList<String> direct=new ArrayList<>();
        Tile(String id){ids.add(id);}
        Tile(String label,Collection<String> items){name=label;ids.addAll(items);}
        boolean folder(){return name!=null;}
        String id(){return ids.get(0);}
        Tile copy(){Tile t=new Tile(name,ids);t.direct.addAll(direct);return t;}
        void normalize(){if(ids.size()<2){name=null;direct.clear();}}
    }
    final List<List<Tile>> pages=new ArrayList<>();
    final ArrayList<Tile> dock=new ArrayList<>();
    final LinkedHashSet<String> shelf=new LinkedHashSet<>();
    final SortedSet<Integer> locked=new TreeSet<>();
    final Map<Integer,String> titles=new LinkedHashMap<>();
    final int capacity;

    Board(int capacity){
        if(capacity<4||capacity%4!=0)throw new IllegalArgumentException("four columns required");
        this.capacity=capacity;
    }
    Board copy(){
        Board b=new Board(capacity);
        for(Tile t:dock)b.dock.add(t.copy());
        b.shelf.addAll(shelf);b.locked.addAll(locked);b.titles.putAll(titles);
        for(List<Tile> page:pages){
            List<Tile> row=new ArrayList<>();
            for(Tile t:page)row.add(t.copy());
            b.pages.add(row);
        }
        return b;
    }
    String fingerprint(){
        try{return encode().toString();}catch(JSONException bad){throw new IllegalStateException(bad);}
    }
    void append(Tile t){
        if(pages.isEmpty()||pages.get(pages.size()-1).size()==capacity)pages.add(new ArrayList<>());
        pages.get(pages.size()-1).add(t);
    }
    void ensurePage(){if(pages.isEmpty())pages.add(new ArrayList<>());}
    List<String> entries(){
        List<String> keys=dockIds();keys.addAll(shelf);
        for(List<Tile> page:pages)for(Tile t:page)keys.addAll(t.ids);
        return keys;
    }
    boolean complete(Set<String> installed){
        List<String> all=entries();
        if(pages.isEmpty()||dock.size()>Layout.LIMIT||all.size()!=installed.size()||!installed.equals(new HashSet<>(all)))return false;
        for(int index:locked)if(index<0||index>=pages.size()||pages.get(index).isEmpty())return false;
        for(Tile t:dock)if(t.ids.isEmpty()||t.folder()!=(t.ids.size()>1)||!t.direct.isEmpty())return false;
        for(List<Tile> page:pages){
            if(page.size()>capacity||(page.isEmpty()&&pages.size()>1))return false;
            for(Tile t:page)if(t.ids.isEmpty()||t.folder()!=(t.ids.size()>1))return false;
        }
        return true;
    }
    List<String> dockIds(){
        List<String> ids=new ArrayList<>();
        for(Tile t:dock)ids.addAll(t.ids);
        return ids;
    }
    Tile inDock(String id){
        for(Tile t:dock)if(t.ids.contains(id))return t;
        return null;
    }
    private static JSONArray encodeRow(List<Tile> tiles)throws JSONException{
        JSONArray cells=new JSONArray();
        for(Tile t:tiles){
            if(t.folder())cells.put(new JSONObject().put("label",t.name).put("items",new JSONArray(t.ids)).put("direct",new JSONArray(t.direct)));
            else cells.put(t.id());
        }
        return cells;
    }
    JSONObject encode()throws JSONException{
        JSONArray screens=new JSONArray();
        for(List<Tile> page:pages)screens.put(encodeRow(page));
        JSONArray names=new JSONArray();
        for(int i=0;i<pages.size();i++)names.put(titles.getOrDefault(i,""));
        return new JSONObject().put("capacity",capacity).put("screens",screens).put("dock",encodeRow(dock))
            .put("shelf",new JSONArray(shelf)).put("locked",new JSONArray(locked)).put("titles",names);
    }
    static Board decode(JSONObject raw)throws JSONException{
        Board b=new Board(raw.getInt("capacity"));
        JSONArray screens=raw.getJSONArray("screens");
        for(int i=-1;i<screens.length();i++){
            JSONArray cells=i<0?raw.getJSONArray("dock"):screens.getJSONArray(i);
            List<Tile> page=new ArrayList<>();
            for(int j=0;j<cells.length();j++){
                JSONObject group=cells.optJSONObject(j);
                if(group==null)page.add(new Tile(cells.getString(j)));
                else{
                    JSONArray members=group.getJSONArray("items");
                    List<String> ids=new ArrayList<>();
                    for(int k=0;k<members.length();k++)ids.add(members.getString(k));
                    if(!ids.isEmpty()){
                        Tile t=new Tile(group.getString("label"),ids);
                        JSONArray direct=group.optJSONArray("direct");
                        if(direct!=null)for(int k=0;k<direct.length()&&k<3;k++)t.direct.add(direct.getString(k));
                        t.normalize();page.add(t);
                    }
                }
            }
            if(i<0)b.dock.addAll(page);else b.pages.add(page);
        }
        JSONArray shelf=raw.optJSONArray("shelf"),locks=raw.optJSONArray("locked"),names=raw.optJSONArray("titles");
        if(shelf!=null)for(int i=0;i<shelf.length();i++)b.shelf.add(shelf.getString(i));
        if(locks!=null)for(int i=0;i<locks.length();i++)b.locked.add(locks.getInt(i));
        if(names!=null)for(int i=0;i<names.length();i++)if(!names.optString(i).isEmpty())b.titles.put(i,names.getString(i));
        b.repairLinks();
        return b;
    }
    /** Preserve existing order and page breaks. New launchable apps go on the last page. */
    Board reconcile(Set<String> installed,int limit){
        Board b=new Board(limit);
        Set<String> missing=new LinkedHashSet<>(installed);
        for(Tile old:dock){
            if(b.dock.size()==Layout.LIMIT)break;
            Tile t=old.copy();t.ids.removeIf(id->!missing.remove(id));
            if(!t.ids.isEmpty()){t.direct.clear();t.normalize();b.dock.add(t);}
        }
        for(String id:shelf)if(missing.remove(id))b.shelf.add(id);
        for(int p=0;p<pages.size();p++){
            List<Tile> page=pages.get(p);
            boolean started=false;
            for(Tile old:page){
                Tile t=old.copy();
                t.ids.removeIf(id->!missing.remove(id));
                if(t.ids.isEmpty())continue;
                t.normalize();
                if(!started||b.pages.get(b.pages.size()-1).size()==limit){
                    int i=b.pages.size();
                    if(locked.contains(p))b.locked.add(i);
                    if(titles.containsKey(p))b.titles.put(i,titles.get(p));
                    b.pages.add(new ArrayList<>());started=true;
                }
                b.append(t);
            }
        }
        if(!missing.isEmpty()&&(b.locked.contains(b.pages.size()-1)||b.titles.containsKey(b.pages.size()-1)))
            b.pages.add(new ArrayList<>());
        for(String id:missing)b.append(new Tile(id));
        b.ensurePage();b.repairLinks();
        return b;
    }
    static final class Source {
        final Tile tile;
        final String member;
        // A null member moves a whole cell. Keep support for old dock references (null tile, ID).
        Source(Tile tile,String member){this.tile=tile;this.member=member;}
        boolean whole(){return member==null;}
        boolean folder(){return whole()&&tile.folder();}
        String id(){return whole()?tile.id():member;}
    }
    int pageOf(Tile t){
        if(t==null)return -1;
        for(int i=0;i<pages.size();i++)if(pages.get(i).contains(t))return i;
        return -1;
    }
    boolean has(Source s){
        if(s.tile==null)return s.member!=null&&inDock(s.member)!=null;
        return (dock.contains(s.tile)||pageOf(s.tile)>=0)&&(s.whole()||s.tile.ids.contains(s.member));
    }
    private Tile take(Source s){
        if(s.tile==null)return take(new Source(inDock(s.member),s.member));
        List<Tile> page=dock.contains(s.tile)?dock:pages.get(pageOf(s.tile));
        if(s.whole()){page.remove(s.tile);return s.tile;}
        s.tile.ids.remove(s.member);
        if(s.tile.ids.isEmpty())page.remove(s.tile);
        else s.tile.normalize();
        return new Tile(s.member);
    }
    private void trim(){
        for(int i=pages.size()-1;i>=0;i--)if(pages.get(i).isEmpty()){
            int old=pages.size();pages.remove(i);
            for(int p=i;p<old;p++){
                if(titles.containsKey(p+1))titles.put(p,titles.get(p+1));else titles.remove(p);
            }
        }
        ensurePage();repairLinks();
    }
    boolean editable(Source s){
        return has(s)&&!locked.contains(pageOf(s.tile));
    }
    private boolean canLeave(Source s,int destination){
        if(!editable(s))return false;
        int from=pageOf(s.tile);
        return !s.whole()||from<0||from==destination||pages.get(from).size()>1||locked.isEmpty()||locked.last()<from;
    }
    // index is the intended final slot. Overflow cascades onto the next page.
    Tile place(Source source,int page,int index){
        if(page<0||page>pages.size()||locked.contains(page)||!canLeave(source,page))return null;
        Tile moved=take(source);
        while(true){
            if(page==pages.size())pages.add(new ArrayList<>());
            List<Tile> target=pages.get(page);
            target.add(Math.min(Math.max(0,index),Math.min(target.size(),capacity-1)),moved);
            if(target.size()<=capacity)break;
            moved=target.remove(capacity);
            do{page++;}while(locked.contains(page));index=0;
        }
        trim();
        if(source.whole())return source.tile;
        return find(source.member);
    }
    Tile find(String id){
        for(List<Tile> page:pages)for(Tile t:page)if(t.ids.contains(id))return t;
        return null;
    }
    boolean join(Source source,Tile into,String name){
        if(source.folder()||source.tile==into||into.ids.contains(source.id())||
            (pageOf(into)<0&&!dock.contains(into))||locked.contains(pageOf(into))||!canLeave(source,pageOf(into)))return false;
        Tile app=take(source);
        if(!into.folder())into.name=name;
        into.ids.add(app.id());
        trim();return true;
    }
    boolean reorderMember(Source source,int index){
        if(source.whole()||source.tile==null||!editable(source))return false;
        List<String> members=source.tile.ids;
        members.remove(source.member);
        members.add(Math.min(Math.max(index,0),members.size()),source.member);
        return true;
    }
    boolean toShelf(Source source){
        // A minus acts on one launcher entry, including a member of a dock folder.
        if(!canLeave(source,-1)||source.folder()||shelf.contains(source.id()))return false;
        shelf.add(take(source).id());
        trim();return true;
    }
    boolean toDock(Source source,int index){
        if(!has(source))return false;
        boolean rearrange=source.whole()?dock.contains(source.tile):source.tile==null&&!inDock(source.id()).folder();
        if(!canLeave(source,-1)||(!rearrange&&dock.size()>=Layout.LIMIT))return false;
        Tile t=take(source);t.direct.clear();
        dock.add(Math.min(Math.max(index,0),dock.size()),t);
        trim();return true;
    }
    int width(Tile t){
        if(t==null||!t.folder()||t.direct.isEmpty())return 1;
        int p=pageOf(t);if(p<0)return 1;
        List<Tile> page=pages.get(p);int at=page.indexOf(t);
        if(at+t.direct.size()>=page.size())return 1;
        for(int j=0;j<t.direct.size();j++){
            Tile next=page.get(at+1+j);
            if(next.folder()||!next.id().equals(t.direct.get(j)))return 1;
        }
        return 1+t.direct.size();
    }
    void repairLinks(){
        for(List<Tile> page:pages)for(Tile t:page)if(!t.direct.isEmpty()&&width(t)==1)t.direct.clear();
    }
    boolean swapDirect(Tile f,String member,int slot){
        int p=pageOf(f);
        if(p<0||locked.contains(p)||slot<0||slot>=width(f)-1||!f.ids.contains(member))return false;
        List<Tile> page=pages.get(p);
        f.ids.set(f.ids.indexOf(member),f.direct.set(slot,member));
        page.set(page.indexOf(f)+slot+1,new Tile(member));return true;
    }
    /** A move and the highlight use this exact same plan. No page mutates during hover. */
    static final class Transfer {
        final int from,dest,i,n,j,m;
        final boolean insert,row;
        final List<Tile> left,right;
        Transfer(int from,int dest,int i,int n,int j,int m,boolean insert,boolean row,List<Tile> a,List<Tile> b){
            this.from=from;this.dest=dest;this.i=i;this.n=n;this.j=j;this.m=m;
            this.insert=insert;this.row=row;left=a;right=b;
        }
    }
    private static int blockAt(List<Tile> cells,int index){
        for(int i=Math.max(0,index-3);i<=index&&i<cells.size();i++){
            Tile head=cells.get(i);
            if(head.folder()&&!head.direct.isEmpty()&&i+head.direct.size()>=index)return i;
        }
        return -1;
    }
    int blockAt(int page,int i){
        return page<0||page>=pages.size()?-1:blockAt(pages.get(page),i);
    }
    private static boolean gapAllowed(List<Tile> cells,int at){
        return at==0||at>=cells.size()||blockAt(cells,at)<0||blockAt(cells,at)==at;
    }
    private static int looseSpan(List<Tile> cells,int at,int width){
        if(!cells.get(at).folder())return -1;
        for(int i=at;i>=0&&i>at-width;i--){
            if(i+width>cells.size()||i%4+width>4)continue;
            boolean loose=true;
            for(int j=i;j<i+width;j++)if(blockAt(cells,j)>=0){loose=false;break;}
            if(loose)return i;
        }
        return -1;
    }
    // Avoid taking half of a neighbouring group after a short row has wrapped.
    private static int[] rowSpan(List<Tile> cells,int at){
        int start=at-at%4,end=Math.min(start+4,cells.size());
        int group=blockAt(cells,at);
        if(group>=0){
            int last=group+1+cells.get(group).direct.size();
            if(group<start||last>end)return new int[]{group,last-group};
        }
        int prev=blockAt(cells,start);
        if(prev>=0&&prev<start)start=prev+1+cells.get(prev).direct.size();
        int next=blockAt(cells,end-1);
        if(next>=0&&next+cells.get(next).direct.size()>=end)end=next;
        return new int[]{start,end-start};
    }
    Transfer transfer(Tile head,int dest,int at,boolean insert){
        int from=pageOf(head);
        if(from<0||!head.folder()||dest<0||dest>pages.size()||locked.contains(from)||locked.contains(dest))return null;
        List<Tile> a=new ArrayList<>(pages.get(from));
        List<Tile> b=dest==from?a:dest==pages.size()?new ArrayList<>():new ArrayList<>(pages.get(dest));
        int i=a.indexOf(head),n=width(head),j=Layout.clamp(at,0,b.size());
        if(a==b&&j>=i&&j<i+n)return null;
        if(insert||j==b.size()){
            if(n==1||a!=b&&n<4&&b.size()+n>capacity)return null;
            List<Tile> block=new ArrayList<>(a.subList(i,i+n));a.subList(i,i+n).clear();
            if(a==b&&j>i)j-=n;
            // Snap to a complete group boundary, including on a short last line.
            j=Math.min(j,capacity-n);
            while(j>=0&&(j%4+n>4||!gapAllowed(b,j)))j--;
            if(j<0||a==b&&i==j)return null;
            b.addAll(j,block);
            if(b.size()>capacity){
                if(!gapAllowed(b,capacity))return null;
                List<Tile> tail=new ArrayList<>(b.subList(capacity,b.size()));
                b.subList(capacity,b.size()).clear();
                a.addAll(tail.size()==n?i:a.size(),tail);
            }
            if(a.isEmpty()&&!locked.isEmpty()&&locked.last()>from)return null;
            return new Transfer(from,dest,i,n,j,0,true,n==4,a,b);
        }
        int target=blockAt(b,j),m=target<0?1:1+b.get(target).direct.size();
        if(target>=0)j=target;
        if(n==1&&m==1)return null;
        boolean row=n==4&&m==4;
        if(n!=m){
            int loose=n==1?looseSpan(a,i,m):m==1?looseSpan(b,j,n):-1;
            if(loose>=0){
                if(n==1){i=loose;n=m;}else{j=loose;m=n;}
            }else{
                int[] left=rowSpan(a,i),right=rowSpan(b,j);
                i=left[0];n=left[1];j=right[0];m=right[1];row=true;
            }
        }
        if(n<1||m<1||a==b&&i<j+m&&j<i+n||a!=b&&(a.size()-n+m>capacity||b.size()-m+n>capacity))return null;
        List<Tile> left=new ArrayList<>(a.subList(i,i+n)),right=new ArrayList<>(b.subList(j,j+m));
        if(n==4&&m<4&&j+m==b.size()&&target<0){
            // The short tail belongs at the end, so later full rows stay aligned.
            b.subList(j,j+m).clear();b.addAll(j,left);a.subList(i,i+n).clear();
            if(a==b||a.subList(i,a.size()).stream().anyMatch(Tile::folder))a.addAll(right);
            else a.addAll(i,right);
        }else{
            int targetIndex=a==b&&i<j?j+m-n:j;
            a.subList(i,i+n).clear();a.addAll(i,right);
            b.subList(targetIndex,targetIndex+m).clear();b.addAll(targetIndex,left);
        }
        return new Transfer(from,dest,i,n,j,m,false,row,a,b);
    }
    boolean moveBlock(Tile head,int dest,int at,boolean insert){
        Transfer change=transfer(head,dest,at,insert);
        if(change==null)return false;
        List<Tile> left=pages.get(change.from);left.clear();left.addAll(change.left);
        if(change.from!=dest){
            if(dest==pages.size())pages.add(new ArrayList<>());
            List<Tile> right=pages.get(dest);right.clear();right.addAll(change.right);
        }
        trim();return true;
    }
    boolean movePage(int from,int to){
        if(from==to||from<0||to<0||from>=pages.size()||to>=pages.size())return false;
        if(locked.contains(from)||locked.contains(to))return false;
        Collections.swap(pages,from,to);
        String a=titles.remove(from),b=titles.remove(to);
        if(a!=null)titles.put(to,a);if(b!=null)titles.put(from,b);
        return true;
    }
}
