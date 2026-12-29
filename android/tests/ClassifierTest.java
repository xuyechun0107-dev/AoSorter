package com.aosorter.home;

import org.json.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class ClassifierTest {
    static JSONObject asset(String file)throws Exception{
        return new JSONObject(new String(Files.readAllBytes(Paths.get("assets",file+".json")),StandardCharsets.UTF_8));
    }
    static AppClassifier classifier;
    static final String NONE="其他";
    static void check(String expected, AppClassifier.Result actual,String message){
        assert expected.equals(actual.category):message+" expected "+expected+", got "+actual.category+" via "+actual.source;
    }
    static void checkName(String name,String expected){
        check(expected,classifier.classify("test.app.client",name,false,null,null,null),name);
    }
    static void unique(Map<String,String> index,String key,String category){
        assert !key.isEmpty();
        String prev=index.put(key,category);
        assert prev==null:key+" occurs twice in "+prev+" and "+category;
    }
    static void validate(JSONObject rules,JSONObject catalog,JSONObject broad)throws Exception{
        Map<String,String> ids=new HashMap<>(),titles=new HashMap<>(),segments=new HashMap<>(),terms=new HashMap<>();
        Map<String,String> families=new HashMap<>(),descriptions=new HashMap<>();
        for(Iterator<String> it=rules.keys();it.hasNext();){
            String g=it.next();assert broad.has(g):g;
            JSONArray values=rules.getJSONArray(g);
            for(int i=0;i<values.length();i++)unique(terms,AppClassifier.normalize(values.getString(i)),g);
        }
        for(Iterator<String> it=catalog.keys();it.hasNext();){
            String g=it.next();assert rules.has(g)&&!NONE.equals(g)&&!g.startsWith("系统"):g;
            JSONObject row=catalog.getJSONObject(g);
            JSONArray products=row.optJSONArray("families"),phrases=row.optJSONArray("descriptions");
            if(products!=null)for(int i=0;i<products.length();i++){
                String product=products.getString(i);
                assert product.split("\\.").length>=2:product;
                unique(families,product,g);
                check(g,classifier.classify(product+".feature","候选",false,null,null,null),product);
            }
            if(phrases!=null)for(int i=0;i<phrases.length();i++){
                String phrase=phrases.getString(i);
                unique(descriptions,AppClassifier.normalize(phrase),g);
                check(g,classifier.description(phrase),phrase);
            }
            JSONArray packages=row.getJSONArray("packages"),names=row.getJSONArray("names"),tokens=row.getJSONArray("tokens");
            for(int i=0;i<packages.length();i++){
                String id=packages.getString(i);
                assert id.matches("[a-zA-Z][\\w]*(\\.[a-zA-Z][\\w]*)+"):id;
                unique(ids,id.toLowerCase(Locale.ROOT),g);
                check(g,classifier.classify(id,"别名",false,"工具","阅读",null),id);
            }
            for(int i=0;i<names.length();i++){
                String name=names.getString(i);
                unique(titles,AppClassifier.normalize(name),g);checkName(name,g);
            }
            for(int i=0;i<tokens.length();i++){
                String key=tokens.getString(i);
                assert key.matches("[a-z0-9_]+"):key;
                unique(segments,key,g);
                check(g,classifier.classify("test.unlisted."+key,"星河",false,null,null,null),key);
            }
        }
        System.out.printf("Offline catalog: %d categories + 3 system groups, %d IDs, %d aliases, %d product tokens, %d phrases%n",
            catalog.length(),ids.size(),titles.size(),segments.size(),terms.size());
        System.out.printf("Product families: %d, local description phrases: %d%n",families.size(),descriptions.size());
    }
    static void corpus()throws Exception{
        List<String> rows=new ArrayList<>();
        Map<String,Integer> sources=new TreeMap<>();
        int correct=0,unknown=0,wrong=0,labels=0,titleOnlyHit=0;
        for(String row:Files.readAllLines(Paths.get("tests/apps.tsv"),StandardCharsets.UTF_8)){
            if(row.startsWith("#")||row.trim().isEmpty())continue;
            String[] item=row.split("\t");assert item.length==3:row;
            String expected=item[0],name=item[1],id=item[2];
            if(id.equals("-"))labels++;
            AppClassifier.Result r=classifier.classify(id,name,false,null,null,null);
            if(expected.equals(r.category))correct++;
            else{
                if(r.category.equals(NONE))unknown++;else wrong++;
                System.out.println(name+" expected "+expected+", got "+r.category);
            }
            if(expected.equals(classifier.classify("",name,false,null,null,null).category))titleOnlyHit++;
            rows.add(row+"\t"+r.category+"\t"+r.source);
            sources.put(r.source,sources.getOrDefault(r.source,0)+1);
        }
        Files.write(Paths.get("build/tests/categories.tsv"),rows,StandardCharsets.UTF_8);
        System.out.printf("Curated fixtures: %d (%d without package), correct %d, other %d, wrong %d. Titles alone correct %d. %s%n",
            rows.size(),labels,correct,unknown,wrong,titleOnlyHit,sources);
        assert rows.size()>=203&&wrong==0&&unknown==0;
    }
    static void signals()throws Exception{
        checkName("ＱＱ　音乐","影音");
        checkName("ＱＱ邮箱","办公");
        checkName("We\u200BChat","社交");
        checkName("ＷＰＳ Office","办公");
        checkName("企业微信","办公");
        checkName("1Password","安全隐私");
        checkName("Local Password Manager","安全隐私");
        checkName("小蓝视频剪辑器","摄影");
        checkName("京东健康","医疗健康");
        checkName("百度输入法","工具");
        checkName("Music Player","影音");
        checkName("火山读书笔记","知识管理");
        checkName("随手笔记-日记备忘录记事本","知识管理");
        checkName("云帆股票炒股理财","金融交易");
        checkName("音频音乐大师剪辑","影音");
        checkName("蓝山电话备份","工具");
        checkName("高山家庭维修","生活");
        checkName("雪山计算机二级","学习翻译");
        checkName("静夜小组件","工具");
        checkName("天澜陪诊","医疗健康");
        checkName("商户端日常管理","办公");
        checkName("音乐音乐银行",NONE);
        checkName("音乐股票银行",NONE);
        checkName("欢喜云","浏览网盘");
        check("智能生活",classifier.description("通过智能设备管理控制家电"),"devices");
        check("影音",classifier.component("org.example.MusicPlayerActivity"),"component");
        check("生活",classifier.component("org.example.WeatherMainActivity"),"main component");
        check("游戏",classifier.component("com.example.GameActivity"),"game activity");
        for(String name:new String[]{null,"","MainActivity","com.bank.client.MainActivity",
                "org.sample.PowerBankActivity","org.maps.MainActivity","org.game.WeatherActivityOld"})
            check(NONE,classifier.component(name),"ambiguous activity "+name);
        checkName("指南针股票","金融交易");
        checkName("炒股工具箱","金融交易");
        checkName("小小指南针","工具");
        checkName("TT语音-找游戏搭子","社交");
        checkName("宝宝大扫除-宝宝巴士习惯养成","学习翻译");
        checkName("机场巴士","出行");
        checkName("美物清单","购物");
        checkName("临时购物清单","购物");
        check("学习翻译",classifier.classify("com.sinyee.babybus.tiny","奇妙冒险",false,null,null,null),"product family");
        check(NONE,classifier.classify("com.sinyee.babybusfake.tiny","未知",false,null,null,null),"near family");
        check("出行",classifier.description("城市实时公交查询和地铁换乘指南"),"purpose");
        check("安全隐私",classifier.description("A local password manager for the family."),"English purpose");
        check(NONE,classifier.description("可用于在线购物或视频剪辑"),"mixed purpose");
        check(NONE,classifier.description("我们保护您的隐私，使用前请阅读用户协议。"),"boilerplate");
        check(NONE,classifier.description(null),"no metadata");
        checkName("青城语音导游","出行");
        checkName("行者-骑行徒步跑步工具","医疗健康");
        checkName("糯米英语词典","学习翻译");
        checkName("天气预报","生活");
        checkName("都市实时公交","出行");
        checkName("飞书极速版","办公");
        checkName("Signal Lite","海外社交");
        checkName("中国移动-全国统一官方服务平台","生活");
        checkName("得物｜随时发现好物","购物");
        checkName("作业帮家长版·辅导作业","学习翻译");
        checkName("云端输入法助手","工具");
        checkName("City News","阅读");
        checkName("旅行笔记","知识管理");
        checkName("闪念胶囊","知识管理");
        checkName("锤子应用商店","工具");
        checkName("锤子阅读","阅读");
        checkName("华为智慧生活","智能生活");
        checkName("荣耀商城","购物");
        checkName("小米社区","社交");
        checkName("Loop",NONE);
        checkName("Migi",NONE);
        check("医疗健康",classifier.classify("com.justjump.loop","Loop",false,null,null,null),"specific training app");
        check("知识管理",classifier.classify("cn.com.focus.migi","Migi",false,null,null,null),"specific note app");
        check("影音",classifier.classify("org.sample.player","Loop",false,null,"影音",null),"same name, different product");
        checkName("Video Editor","摄影");
        checkName("小鸟视频会议","办公");
        checkName("Office Calendar","办公");
        checkName("AWESOME-FITNESS","医疗健康");
        for(String name:new String[]{"","星河","未知应用","伴侣助手","信息时代","管家","助手","百度客服","下载王","微信分销","QQuestion",
                "swordfish","powerbank","banker","chair","Camerado","mapster","hotelsnow","somewhere","Xylophone","office365x","OfficeMate","助手小Q","音乐银行"}){
            checkName(name,NONE);
        }
        // One launcher APK with multiple aliases should not force the package's category on each entry.
        check("影音",classifier.classify("com.tencent.mm","音乐播放器",true,null,null,null),"alias");
        check("出行",classifier.classify("test.multiple","山间地图",true,null,"办公",()->"QQ"),"alias");
        check(NONE,classifier.classify("test.multiple","无类别",true,null,null,()->"QQ"),"no shared title");
        check("阅读",classifier.classify("com.tencent.weread","别名",false,null,"社交",null),"ID");
        check("出行",classifier.classify("demo.opaque","咕咕",false,"出行","社交",null),"role");
        check("游戏",classifier.classify("unlisted.app","音乐大师",false,null,"游戏",null),"category");
        check("游戏",classifier.classify(null,"未标明",false,null,"游戏",null),"system");
        check("购物",classifier.classify("demo.opaque","咕咕",false,null,null,()->"淘宝"),"app title");
        check("出行",classifier.classify("com.example.navigation.android","咕咕",false,null,null,null),"package token");
        check(NONE,classifier.classify("com.bank.placeholder","小鲸",false,null,null,null),"vendor");
        check(NONE,classifier.classify("com.bank.placeholder","com.bank.placeholder",false,null,null,null),"label is package");
        check(NONE,classifier.classify("com.tencent.mm.fake","小鲸",false,null,null,null),"near ID");
        check("游戏",classifier.classify("com.happyelements.AndroidAnimal.wdj","小鲸",false,null,null,null),"distribution channel");
        AppClassifier editions=new AppClassifier(new JSONObject(),new JSONObject(
            "{\"游戏\":{\"packages\":[\"org.firm.island.mi\",\"org.firm.shared.mi\"]},"+
            "\"工具\":{\"packages\":[\"org.firm.shared.wdj\"]}}"));
        check("游戏",editions.classify("org.firm.island","小鲸",false,null,null,null),"original edition");
        check("游戏",editions.classify("org.firm.island.huawei","小鲸",false,null,null,null),"same game across stores");
        check("出行",editions.classify("org.firm.island.vivo","小鲸",false,null,"出行",null),"declaration beats guessed channel");
        for(String pkg:new String[]{"org.firm.shared","org.firm.shared.oppo","org.firm.island2.mi",
                "org.firm.island.mi.wdj","org.firm.island.publisher","org.firm.mi"})
            check(NONE,editions.classify(pkg,"小鲸",false,null,null,null),"unknown or conflicting channel "+pkg);
        check(NONE,classifier.classify("com.tencent.tmgp.unrelated.mi","小鲸",false,null,null,null),"unknown channel base");
        check(NONE,classifier.classify("com.unknown.tools","小鲸",false,null,null,null),"generic package");
        check("出行",classifier.classify("com.happyelements.AndroidAnimal.wdj","小鲸",false,"出行",null,null),"role beats inferred channel");
        check(NONE,classifier.classify("com.tencent.app","小鲸",false,null,null,null),"vendor");
        check(NONE,classifier.classify("com.baidu.placeholder","小鲸",false,null,null,null),"vendor");
        check(NONE,classifier.classify(null,null,false,null,null,null),"null");
        check("办公",new AppClassifier(new JSONObject(),new JSONObject()).classify("test.app","未知",false,null,"办公",null),"no assets");
        check("办公",new AppClassifier(new JSONObject(),asset("catalog")).classify("com.tencent.wework","未知",false,null,null,null),"only catalog");
        check("办公",new AppClassifier(asset("rules"),new JSONObject()).classify("test.app","办公小助手",false,null,null,null),"only keywords");
        Layout layout=new Layout();
        Map<String,String> details=Collections.singletonMap("a","金融交易");
        Map<String,String> compact=Collections.singletonMap("金融交易","财务金融");
        layout.compact=true;
        assert layout.category("a",details,compact).equals("财务金融");
        layout.move(details.keySet(),"手动分组");
        assert layout.copy().category("a",details,compact).equals("手动分组");
        layout.move(details.keySet(),null);
        assert layout.category("a",details,compact).equals("财务金融");
        System.out.println("Classification edge cases and manual override passed");
    }
    public static void main(String[] args)throws Exception{
        JSONObject rules=asset("rules"),catalog=asset("catalog");
        classifier=new AppClassifier(rules,catalog);
        validate(rules,catalog,asset("compact"));
        corpus();signals();
    }
}
