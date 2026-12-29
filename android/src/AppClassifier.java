package com.aosorter.home;

import org.json.*;
import java.text.Normalizer;
import java.util.*;
import java.util.function.Supplier;

/** Offline, per-launcher-entry classification. Manual choices live in Layout, never in this index. */
final class AppClassifier {
    static final String OTHER="其他";
    static final class Result {
        final String category,source;
        Result(String category,String source){this.category=category;this.source=source;}
    }
    private static final Result UNKNOWN=new Result(OTHER,"未识别");
    private static final String[] EDITIONS={"极速版","国际版","专业版","标准版","客户端","轻量版","高清版","官方版","青春版","精简版","大字版","关怀版"," beta"," lite"," pro"," hd"};
    private static final String SEPARATORS="—–-｜|·:：";
    private static final Set<String> CHANNELS=new HashSet<>(Arrays.asList("mi","xiaomi","huawei","honor","oppo","vivo","nearme","wdj","yyb","aligames"));
    private static final Set<String> SUFFIXES=new HashSet<>(Arrays.asList("android","app","mobile","client","cn","global","pro","lite","release","free"));
    private static final Set<String> WEAK=new HashSet<>(Arrays.asList("工具","指南针","设置","资讯","健康","视频","游戏","工具箱","京东","美团","淘宝","utility","utilities"));
    private final Map<String,String> packages=new HashMap<>(),names=new HashMap<>(),tokens=new HashMap<>();
    private final Map<String,String> families=new HashMap<>(),channelBases=new HashMap<>();
    private final List<Term> terms=new ArrayList<>(),descriptions=new ArrayList<>();
    private static final class Term {
        final String key,category;
        final int priority;
        Term(String key,String category){
            this.key=key;this.category=category;
            // "指南针股票" describes a stock app. A generic tool name must not win on length.
            priority=WEAK.contains(key)?1:key.length();
        }
        boolean matches(String text){
            for(int i=text.indexOf(key);i>=0;i=text.indexOf(key,i+1)){
                int end=i+key.length();
                if(i>0&&word(key.charAt(0))&&word(text.charAt(i-1)))continue;
                if(end<text.length()&&word(key.charAt(key.length()-1))&&word(text.charAt(end)))continue;
                return true;
            }
            return false;
        }
    }
    private static boolean word(char c){return c>='a'&&c<='z'||c>='0'&&c<='9';}
    // Keep word boundaries for Latin names, and allow "ＱＱ 音乐" and "QQ音乐" to match.
    static String normalize(String name){
        if(name==null||name.isEmpty())return "";
        String text=Normalizer.normalize(name.substring(0,Math.min(256,name.length())),Normalizer.Form.NFKC).toLowerCase(Locale.ROOT);
        StringBuilder key=new StringBuilder();
        boolean space=false;
        for(int i=0;i<text.length();i++){
            char ch=text.charAt(i);
            if(Character.getType(ch)==Character.FORMAT)continue;
            if(!Character.isLetterOrDigit(ch)){space=true;continue;}
            if(space&&word(ch)&&key.length()>0&&word(key.charAt(key.length()-1)))key.append(' ');
            space=false;key.append(ch);
        }
        return key.toString();
    }
    AppClassifier(JSONObject rules,JSONObject catalog){
        for(Iterator<String> it=rules.keys();it.hasNext();){
            String category=it.next();
            indexTerms(rules.optJSONArray(category),terms,category);
        }
        for(Iterator<String> it=catalog.keys();it.hasNext();){
            String category=it.next();
            JSONObject row=catalog.optJSONObject(category);
            if(row==null)continue;
            index(row.optJSONArray("packages"),packages,category);
            index(row.optJSONArray("names"),names,category);
            index(row.optJSONArray("tokens"),tokens,category);
            index(row.optJSONArray("families"),families,category);
            indexTerms(row.optJSONArray("descriptions"),descriptions,category);
        }
        // A catalog may only contain the Xiaomi edition of a game. Accept the same
        // product from another channel, never all releases from its publisher.
        for(Map.Entry<String,String> product:packages.entrySet()){
            String base=channelBase(product.getKey());
            if(base==null)continue;
            String group=product.getValue();
            if(!group.equals(packages.getOrDefault(base,group)))continue;
            channelBases.merge(base,group,(a,b)->a.equals(b)?a:"");
        }
        terms.sort((a,b)->Integer.compare(b.priority,a.priority));
    }
    private void indexTerms(JSONArray values,List<Term> index,String category){
        if(values==null)return;
        for(int i=0;i<values.length();i++){
            String key=normalize(values.optString(i,""));
            if(!key.isEmpty())index.add(new Term(key,category));
        }
    }
    private void index(JSONArray values,Map<String,String> index,String category){
        if(values==null)return;
        for(int i=0;i<values.length();i++){
            String value=values.optString(i,"");
            String key=index==names?normalize(value):value.toLowerCase(Locale.ROOT);
            if(!key.isEmpty())index.put(key,category);
        }
    }
    private String title(String text){
        String hit=names.get(text);
        if(hit!=null)return hit;
        for(String edition:EDITIONS)if(text.endsWith(edition)){
            String base=text.substring(0,text.length()-edition.length());
            if(base.length()>=2&&(hit=names.get(base))!=null)return hit;
        }
        return null;
    }
    private String subtitle(String label){
        // Store titles often append a slogan. Don't interpret a one-letter prefix as a brand.
        if(label==null)return null;
        for(int i=0;i<Math.min(label.length(),100);i++)if(SEPARATORS.indexOf(label.charAt(i))>=0){
            String base=normalize(label.substring(0,i));
            if(base.length()>=2)return title(base);
        }
        return null;
    }
    private String purpose(String text){
        String hit=null,rival=null;
        int priority=0,hits=0,rivals=0;
        for(Term term:terms){
            if(term.priority<priority)break;
            if(!term.matches(text))continue;
            if(hit==null){priority=term.priority;hit=term.category;}
            // Count distinct, equally specific terms. Repeating one word never wins a tie.
            if(hit.equals(term.category))hits++;
            else if(rival==null||rival.equals(term.category)){rival=term.category;rivals++;}
            else return null;
        }
        if(rival==null)return hit;
        if(priority<2||hits==rivals)return null;
        return hits>rivals?hit:rival;
    }
    private String packagePurpose(String pkg){
        // Only the product segment, never a publisher prefix (e.g. com.tencent or com.baidu).
        String[] parts=pkg.split("\\.");
        int i=parts.length-1;
        while(i>2&&SUFFIXES.contains(parts[i]))i--;
        return i>=2?tokens.get(parts[i]):null;
    }
    private static String channelBase(String pkg){
        int end=pkg.lastIndexOf('.');
        if(end<=0||!CHANNELS.contains(pkg.substring(end+1)))return null;
        String base=pkg.substring(0,end);
        int product=base.lastIndexOf('.');
        if(product<=base.indexOf('.')||CHANNELS.contains(base.substring(product+1)))return null;
        return base;
    }
    private String channelPreset(String pkg){
        String base=channelBase(pkg);
        if(base!=null&&packages.containsKey(base))return packages.get(base);
        String group=channelBases.get(base==null?pkg:base);
        return group==null||group.isEmpty()?null:group;
    }
    Result component(String className){
        // Android provides the exported component name, even when the title is opaque.
        // Only inspect an exact purpose such as WeatherActivity, never its namespace.
        if(className==null)return UNKNOWN;
        String name=className.substring(className.lastIndexOf('.')+1).toLowerCase(Locale.ROOT);
        if(!name.endsWith("activity"))return UNKNOWN;
        String key=name.substring(0,name.length()-8);
        if(key.endsWith("main"))key=key.substring(0,key.length()-4);
        String group=tokens.get(key);
        return group==null?UNKNOWN:new Result(group,"入口用途");
    }
    private String productFamily(String pkg){
        // Only dedicated product namespaces. Match the separator too, never a partial word.
        for(int end=pkg.lastIndexOf('.');end>0;end=pkg.lastIndexOf('.',end-1)){
            String group=families.get(pkg.substring(0,end));
            if(group!=null)return group;
        }
        return null;
    }
    Result description(CharSequence raw){
        if(raw==null||raw.length()==0)return UNKNOWN;
        String text=normalize(raw.toString()),hit=null;
        for(Term term:descriptions){
            if(!term.matches(text))continue;
            if(hit!=null&&!hit.equals(term.category))return UNKNOWN;
            hit=term.category;
        }
        return hit==null?UNKNOWN:new Result(hit,"用途说明");
    }
    boolean hasPreset(String packageName){
        return packageName!=null&&packages.containsKey(packageName.toLowerCase(Locale.ROOT));
    }
    Result classify(String packageName,String entryName,boolean multiple,String role,String declared,Supplier<String> appName){
        String pkg=packageName==null?"":packageName.toLowerCase(Locale.ROOT);
        String preset=packages.get(pkg);
        if(!multiple&&preset!=null)return new Result(preset,"包名预设");
        if(role!=null)return new Result(role,"系统用途");
        String text=pkg.equalsIgnoreCase(entryName)?"":normalize(entryName);
        String exact=title(text);
        if(exact!=null)return new Result(exact,"名称预设");

        // A shared APK can expose unrelated tools. Prefer a distinct entry's own function.
        String intent=text.isEmpty()?null:subtitle(entryName);
        if(intent==null)intent=purpose(text);
        if(multiple&&intent!=null)return new Result(intent,"名称识别");
        if(preset!=null)return new Result(preset,"包名预设");
        if(declared!=null&&!"办公".equals(declared))return new Result(declared,"系统分类");
        String channel=channelPreset(pkg);
        if(channel!=null)return new Result(channel,"渠道包名");
        String family=productFamily(pkg);
        if(family!=null)return new Result(family,"产品系列");
        if(intent!=null)return new Result(intent,"名称识别");
        if(!multiple&&appName!=null){
            String alt=normalize(appName.get());
            if(!alt.equals(text)&&!alt.equals(normalize(pkg))){
                String fromApp=title(alt);
                if(fromApp==null)fromApp=purpose(alt);
                if(fromApp!=null)return new Result(fromApp,"应用名称");
            }
        }
        if(declared!=null)return new Result(declared,"系统分类");
        String fromPackage=packagePurpose(pkg);
        return fromPackage==null?UNKNOWN:new Result(fromPackage,"包名识别");
    }
}
