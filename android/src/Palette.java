package com.aosorter.home;

import java.util.*;
import com.aosorter.home.Board.Tile;

/** Hue wheel and cover ordering shared by the flat and folder color layouts. */
final class Palette {
    static final String[] NAMES={"红色","橙色","黄色","绿色","青色","蓝色","紫色","粉色","黑色","灰色","白色"};
    static final int[] SWATCH={0xffe34651,0xfff88122,0xffedbc27,0xff2aa665,0xff27b9c4,0xff3476ed,
        0xff9154ce,0xffe976ac,0xff20232c,0xff979da8,0xfffafafa};
    private static final int[] BANDS={85,165,235,465,570,745,885,1000,1270,1830,2001};
    private static final String[][] SHADES={
        {"粉红","大红","深红"},{"浅橙","橙色","深橙"},{"浅黄","明黄","深黄"},
        {"浅绿","正绿","深绿"},{"浅青","青色","深青"},{"浅蓝","正蓝","深蓝"},
        {"浅紫","紫色","深紫"},{"浅粉","玫粉","深粉"},{"墨黑","黑色","炭黑"},
        {"深灰","中灰","浅灰"},{"灰白","乳白","纯白"}
    };
    static final class Tone {
        final int hue,level,band,shade;
        Tone(int hue,int light){
            int b=0;while(b<BANDS.length&&hue>=BANDS[b])b++;
            this.hue=hue;band=b;level=hue>=1000?hue-1000:light;
            if(b<8)shade=light>=650?0:light<365?2:1;
            else {
                int lo=b==8?1080:b==9?1450:1900,hi=b==8?1180:b==9?1650:1970;
                shade=hue<lo?0:hue<hi?1:2;
            }
        }
    }
    static final Tone UNKNOWN=new Tone(3000,0);
    static Tone rgb(int r,int g,int b){
        int high=Math.max(r,Math.max(g,b)),low=Math.min(r,Math.min(g,b)),delta=high-low;
        if(high<31||delta<.14*high)return new Tone(1000+Math.round(high*1000f/255),0);
        double hue=high==r?(g-b)/(double)delta:high==g?2+(b-r)/(double)delta:4+(r-g)/(double)delta;
        return new Tone((int)Math.round((hue/6+1.04)*1000)%1000,Math.round((high+low)*500f/255));
    }
    /** 4-bit RGB histogram of the visible part of an icon. Ignore transparent corners. */
    static Tone dominant(int[] pixels){
        int[] bins=new int[4096];
        for(int argb:pixels){
            if((argb>>>24)<96)continue;
            bins[bin(argb)]++;
        }
        int best=-1;double weight=0;
        for(int i=0;i<bins.length;i++)if(bins[i]>0){
            int r=i>>8,g=i>>4&15,b=i&15;
            double w=bins[i]*(1+(Math.max(r,Math.max(g,b))-Math.min(r,Math.min(g,b)))/10.);
            if(w>weight){best=i;weight=w;}
        }
        if(best<0)return UNKNOWN;
        int r=0,g=0,b=0;
        for(int px:pixels)if((px>>>24)>=96&&bin(px)==best){r+=px>>16&255;g+=px>>8&255;b+=px&255;}
        return rgb(r/bins[best],g/bins[best],b/bins[best]);
    }
    private static int bin(int pixel){return (pixel>>12&0xf00)|(pixel>>8&0xf0)|(pixel>>4&15);}
    private static final class Cover {
        final List<String> ids;
        final int light;
        final String name;
        Cover(List<String> group,Map<String,Tone> colors){
            ids=new ArrayList<>(group);Tone t=colors.get(ids.get(0));
            name=SHADES[t.band][t.shade];
            int sum=0;for(String id:ids)sum+=colors.get(id).level;
            light=Math.round(sum/(float)ids.size());
        }
    }
    private static int edge(List<Cover> group,boolean last){
        return group.get(last?group.size()-1:0).light;
    }
    // Pick light-to-dark or dark-to-light independently for each chromatic family.
    // Minimize jumps around the full circle before rotating to the chosen start.
    private static int directions(Map<Integer,List<Cover>> groups){
        int best=0;long cost=Long.MAX_VALUE;
        for(int mask=0;mask<256;mask++){
            int bits=Integer.reverse(mask)>>>24;
            int first=-1,prev=-1;long sum=0;
            for(Map.Entry<Integer,List<Cover>> e:groups.entrySet()){
                boolean rev=(bits&(1<<e.getKey()))!=0;
                int level=edge(e.getValue(),rev);
                if(first==-1)first=level;else sum+=(long)(level-prev)*(level-prev);
                prev=edge(e.getValue(),!rev);
            }
            sum+=(long)(first-prev)*(first-prev);
            if(sum<cost||sum==cost&&Integer.bitCount(bits)<Integer.bitCount(best)){cost=sum;best=bits;}
        }
        return best;
    }
    static List<Tile> arrange(Collection<String> input,Map<String,Tone> colors,int first,boolean folders,Set<String> stars){
        Map<Integer,List<String>> buckets=new TreeMap<>();
        List<String> unknown=new ArrayList<>();
        for(String id:input){
            Tone t=colors.getOrDefault(id,UNKNOWN);
            if(t.band>=NAMES.length){unknown.add(id);continue;}
            buckets.computeIfAbsent(t.band*3+t.shade,k->new ArrayList<>()).add(id);
        }
        Map<Integer,List<Cover>> groups=new TreeMap<>();
        for(Map.Entry<Integer,List<String>> e:buckets.entrySet()){
            int band=e.getKey()/3;
            List<String> ids=e.getValue();
            ids.sort(Comparator.<String>comparingInt(k->(band<8?-1:1)*colors.get(k).level).thenComparingInt(k->colors.get(k).hue));
            for(int at=0;at<ids.size();){
                int size=chunk(ids.size()-at,9);
                groups.computeIfAbsent(band,k->new ArrayList<>()).add(new Cover(ids.subList(at,at+size),colors));
                at+=size;
            }
        }
        List<Tile> result=new ArrayList<>();
        int reverse=directions(groups);
        for(int i=0;i<NAMES.length;i++){
            int band=(i+Math.max(first,0))%NAMES.length;
            List<Cover> family=groups.get(band);if(family==null)continue;
            boolean rev=(reverse&(1<<band))!=0;
            if(rev)Collections.reverse(family);
            for(Cover cover:family){
                if(rev)cover.ids.sort(Comparator.<String>comparingInt(k->colors.get(k).level));
                if(!folders){for(String id:cover.ids)result.add(new Tile(id));continue;}
                List<String> members=new ArrayList<>(cover.ids);members.removeAll(stars);
                if(members.size()>1)result.add(new Tile(cover.name,members));
                else if(members.size()==1)result.add(new Tile(members.get(0)));
                for(String id:cover.ids)if(stars.contains(id))result.add(new Tile(id));
            }
        }
        for(String id:unknown)result.add(new Tile(id));
        return result;
    }
    static int chunk(int count,int limit){return count==limit+1?limit-1:Math.min(count,limit);}
}
