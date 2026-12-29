package com.aosorter.home;

import android.text.*;
import android.view.Gravity;
import android.widget.*;
import java.util.*;
import java.util.function.Consumer;
import com.aosorter.home.Layout.Scene;

/** Category-backed dedicated pages. Membership follows classification, with explicit overrides. */
final class ScenePanel {
    private final Home h;
    private final Layout model;
    private final Runnable updated;
    private final Panels.Sheet panel;
    ScenePanel(Home h,Layout draft,Runnable updated){
        this.h=h;model=draft;this.updated=updated;panel=new Panels.Sheet(h,"独立页面");
    }
    void open(){draw();panel.open();}
    private Map<String,Scene> membership(){return model.membership(h.apps.keySet(),h.details(),h.broad);}
    private void draw(){
        panel.body.removeAllViews();
        panel.action("＋  添加独立页",()->newScene(s->{draw();edit(s);}));
        panel.text("独立页排在分类页之后。分类变化时自动跟随，手动选择优先。指定首屏、底栏和锁定页中的应用会留在原处。");
        Map<String,Scene> owners=membership();
        for(Scene s:model.scenes){
            int count=Collections.frequency(owners.values(),s);
            panel.action(s.name+"    ·    "+count+" 个应用"+(count==0?"   空页将跳过":"")+"    ›",()->edit(s));
        }
    }
    private void newScene(Consumer<Scene> chosen){
        Set<String> available=new LinkedHashSet<>(model.custom);
        available.addAll(model.manual.values());available.addAll(h.broad.values());available.addAll(h.categories);
        List<String> names=new ArrayList<>(available);
        names.add(0,"＋ 新建自定义分类");
        Panels.choose(h,"选择独立页分类",names.toArray(new String[0]),-1,n->{
            if(n==0)Panels.input(h,"自定义独立页","","输入分类名称",12,false,s->add(s,true,chosen));
            else add(names.get(n),model.custom.contains(names.get(n)),chosen);
        });
    }
    private void add(String name,boolean custom,Consumer<Scene> chosen){
        for(Scene old:model.scenes)if(old.name.equals(name)){chosen.accept(old);return;}
        Scene s=new Scene(name,custom&&!h.categories.contains(name)&&!h.broad.containsValue(name));
        if(s.custom)model.custom.add(name);model.scenes.add(s);updated.run();chosen.accept(s);
    }
    void place(Set<String> ids,Runnable done){
        List<String> names=new ArrayList<>();
        names.add("＋ 添加独立页");names.add("移出独立页");
        for(Scene s:model.scenes)names.add(s.name);
        Consumer<Scene> move=s->{
            for(String id:ids){
                if(s!=null){
                    model.hidden.remove(id);model.favorites.remove(id);model.assign(s,id,true);
                }else for(Scene existing:model.scenes)model.assign(existing,id,false);
            }
            done.run();
        };
        Panels.choose(h,"独立页面",names.toArray(new String[0]),-1,n->{
            if(n==0)newScene(move);else move.accept(n==1?null:model.scenes.get(n-2));
        });
    }
    private void edit(Scene scene){
        Panels.Sheet settings=new Panels.Sheet(h,scene.name);
        settings.text(scene.custom?"点选会将应用归入此分类，移出专页时保留分类。":"同类应用自动加入，轻点可调整归属。详细分类独立页优先于精简分类。");
        LinearLayout buttons=h.row(false);settings.body.addView(buttons,h.fill(h.dp(40)));
        EditText search=new EditText(h);search.setHint("搜索名称或分类");OrganizerUI.searchField(h,search);h.space(settings.body,8);
        settings.body.addView(search,h.fill(h.dp(39)));h.space(settings.body,8);
        LinearLayout apps=h.row(true);settings.body.addView(apps,h.fill(-2));
        Runnable paint=new Runnable(){
            @Override public void run(){
                apps.removeAllViews();
                String q=search.getText().toString().trim().toLowerCase(Locale.ROOT);
                Map<String,Scene> owners=membership();Map<String,String> details=h.details();
                settings.label.setText(scene.name+"  ·  "+Collections.frequency(owners.values(),scene)+" 项");
                for(Home.App app:h.apps.values()){
                    String id=app.id,cat=model.category(id,details,h.broad);
                    if(model.protectedApp(id)||model.hidden.contains(id)||model.favorites.contains(id))continue;
                    if(!(app.name+" "+cat+" "+app.auto).toLowerCase(Locale.ROOT).contains(q))continue;
                    Scene owner=owners.get(id);boolean on=owner==scene;
                    LinearLayout item=h.row(false);
                    item.setPadding(h.dp(10),0,h.dp(10),0);
                    item.setBackground(h.box(on?Home.LIGHT:Home.WHITE,13));item.setContentDescription("专页 "+app.name);
                    item.addView(h.icon(app),h.dp(32),h.dp(32));h.space(item,10);
                    item.addView(h.label(app.name,14,Home.INK,true),h.share(-1));
                    String tag=on?"✓ 已加入":owner!=null?"移自 "+owner.name:model.pins.contains(id)?"移自首屏":cat;
                    TextView state=h.label(tag,12,on?Home.BLUE:Home.MUTED,false);state.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
                    item.addView(state,h.dp(102),-1);item.setSelected(on);
                    item.setOnClickListener(v->{model.assign(scene,id,!on);updated.run();draw();run();});
                    apps.addView(item,h.fill(h.dp(48)));h.space(apps,4);
                }
                if(apps.getChildCount()==0)apps.addView(Panels.note(h,"暂无符合条件的应用"));
            }
        };
        buttons.addView(h.button("清空选择",false,()->{
            for(Map.Entry<String,Scene> e:membership().entrySet())if(e.getValue()==scene)model.assign(scene,e.getKey(),false);
            updated.run();draw();paint.run();
        }),h.share(-1));h.space(buttons,6);
        buttons.addView(h.button("移除专页",false,()->{model.scenes.remove(scene);settings.close();updated.run();draw();}),h.share(-1));
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int i,int n,int after){}
            public void onTextChanged(CharSequence s,int i,int before,int n){}
            public void afterTextChanged(Editable s){paint.run();}
        });
        paint.run();settings.open();
    }
}
