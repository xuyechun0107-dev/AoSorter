package com.aosorter.home;

import android.database.sqlite.SQLiteException;
import android.widget.*;
import org.json.JSONException;
import java.text.SimpleDateFormat;
import java.util.*;

final class BackupPanel {
    private final Home h;
    private final Panels.Sheet panel;
    private final SimpleDateFormat dates=new SimpleDateFormat("yyyy-MM-dd HH:mm:ss",Locale.CHINA);
    private final Set<Long> checked=new LinkedHashSet<>();
    private boolean select;
    BackupPanel(Home home){h=home;panel=new Panels.Sheet(h,"布局备份");}
    void open(){if(draw())panel.open();}
    private boolean draw(){
        try{render();return true;}catch(SQLiteException e){h.toast("无法读取本机布局备份");return false;}
    }
    private void render(){
        panel.body.removeAllViews();
        List<Archive.Entry> entries=h.archive.list();
        panel.text("只保存这台设备的排列、标记和分类，不包含应用数据。恢复前会自动备份当前桌面。");
        panel.action("＋  备份当前桌面",()->Panels.input(h,"备份当前桌面","","名称（选填）",48,true,label->{
            try{h.archive.save(h.layout,label,false);draw();h.toast("已保存当前桌面");}
            catch(RuntimeException e){h.toast("备份失败，请检查可用空间");}
        }));
        int limit=h.archive.limit();
        panel.action("自动备份保留      "+(limit==0?"全部":"最近 "+limit+" 份")+"  ›",()->{
            int[] limits={5,10,20,0};
            Panels.choose(h,"只清理未命名的自动备份",new String[]{"最近 5 份","最近 10 份","最近 20 份","全部保留"},
                limit==5?0:limit==10?1:limit==20?2:3,index->{
                    Runnable apply=()->{h.archive.setLimit(limits[index]);select=false;checked.clear();draw();};
                    if(limits[index]>0&&entries.stream().filter(e->e.automatic&&e.name.isEmpty()).count()>limits[index])
                        Panels.confirm(h,"清理较早的自动备份？","手动备份和已命名备份都会保留。","调整并清理",apply);
                    else apply.run();
                });
        });
        panel.text("手动备份和已命名的自动备份不参与自动清理。");
        if(entries.isEmpty()){panel.text("暂无备份，应用新布局时会自动保存原桌面。");return;}
        LinearLayout tools=h.row(false);
        tools.addView(h.label("本机备份  ·  "+entries.size(),14,Home.INK,true),h.share(-1));
        if(select){
            TextView remove=h.button("删除所选 "+checked.size(),false,()->{
                if(!checked.isEmpty())Panels.confirm(h,"删除 "+checked.size()+" 份备份？","删除后无法恢复这些备份，不会改变当前桌面。","删除",()->{
                    h.archive.remove(checked);select=false;checked.clear();draw();
                });
            });
            remove.setEnabled(!checked.isEmpty());remove.setTextColor(0xffad4537);tools.addView(remove,-2,h.dp(37));h.space(tools,5);
        }
        tools.addView(h.button(select?"取消":"管理",false,()->{select=!select;checked.clear();draw();}),-2,h.dp(37));
        panel.body.addView(tools,h.fill(h.dp(50)));
        if(select)panel.action("勾选较早的未命名自动备份",()->{
            boolean first=true;
            for(Archive.Entry e:entries)if(e.automatic&&e.name.isEmpty()){
                if(!first)checked.add(e.id);first=false;
            }
            draw();
        });
        for(Archive.Entry e:entries){
            LinearLayout cell=h.row(true);boolean on=checked.contains(e.id);
            cell.setPadding(h.dp(14),h.dp(8),h.dp(14),h.dp(8));
            cell.setBackground(h.box(on?Home.LIGHT:Home.WHITE,15));
            String title=e.name.isEmpty()?(e.automatic?"自动备份":"手动备份"):e.name;
            cell.addView(h.label((on?"✓  ":"")+title,15,Home.INK,true),h.fill(h.dp(25)));
            cell.addView(h.label(dates.format(new Date(e.time))+"   ·   "+e.screens+" 屏   ·   "+e.items+" 项",12,Home.MUTED,false),h.fill(h.dp(23)));
            cell.setContentDescription("备份 "+title);cell.setOnClickListener(v->{
                if(select){if(!checked.remove(e.id))checked.add(e.id);draw();}
                else details(e,title);
            });
            panel.body.addView(cell,h.fill(-2));h.space(panel.body,6);
        }
    }
    private void details(Archive.Entry e,String name){
        Layout existing=new Layout();
        try{existing.restore(h.archive.read(e.id));h.reconcile(existing);}
        catch(JSONException|RuntimeException bad){h.toast("无法预览这份备份");return;}
        Panels.choose(h,name,new String[]{"预览布局","修改或清空名称","恢复此备份…","删除此备份…"},-1,i->{
            if(i==0)new PagePanel(h,"恢复预览",existing.board,-1,false,null).open();
            if(i==1)Panels.input(h,"备份名称",e.name,"留空可清除名称",48,true,s->{h.archive.rename(e.id,s);draw();});
            if(i==2)Panels.confirm(h,"恢复这份备份？","将恢复 "+existing.board.pages.size()+" 屏布局和整理设置。新安装的应用会保留，已卸载的会跳过。当前未应用的编辑会放弃。","恢复",()->{
                h.reconcile(existing);
                if(h.save(existing,0)){panel.close();h.toast("已恢复桌面");}
            });
            if(i==3)Panels.confirm(h,"删除这份备份？","这份备份将无法恢复，当前桌面不受影响。","删除",()->{
                h.archive.remove(Collections.singleton(e.id));draw();
            });
        });
    }
}
