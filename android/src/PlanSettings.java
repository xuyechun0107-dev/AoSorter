package com.aosorter.home;

import android.widget.*;
import java.util.*;

import static com.aosorter.home.Layout.*;

/** Options which do not need to occupy space above the app grid. */
final class PlanSettings {
    private final Home h;
    private final Layout draft;
    private final Board original;
    private final Runnable updated;
    private final Panels.Sheet panel;
    PlanSettings(Home h,Layout draft,Board original,Runnable updated){
        this.h=h;this.draft=draft;this.original=original;this.updated=updated;
        panel=new Panels.Sheet(h,"整理设置");
    }
    void open(){draw();panel.open();}
    private void changed(){updated.run();draw();}
    private void draw(){
        panel.body.removeAllViews();
        panel.section("首屏");
        boolean frozen=draft.frozen(0);
        if(frozen)panel.text("首屏已锁定。回到桌面编辑页，点「页面」解锁首屏后再设置。");
        else{
            panel.option("首屏布局",draft.keepHome?"保留原布局":"自定义常用",()->{
                Panels.choose(h,"首屏布局",new String[]{"保留原布局","自定义常用"},draft.keepHome?0:1,n->{
                    if(n==0&&draft.board!=null&&!draft.board.pages.isEmpty()){
                        for(Board.Tile tile:draft.board.pages.get(0))for(String id:tile.ids)
                            if(draft.hidden.contains(id)||draft.favorites.contains(id)){
                                h.toast("请先还原从首屏移到底栏或回收区的应用");return;
                            }
                    }
                    draft.keepHome=n==0;changed();
                });
            });
            if(draft.keepHome){
                panel.text("保留首屏的图标和文件夹，不向这一屏添加应用。首屏标记和系统夹设置暂停生效。");
            }else{
                panel.option("首屏应用数",Math.min(h.capacity(),Math.max(draft.homeSize,draft.pins.size()))+" 个",()->{
                    String[] labels=new String[h.capacity()];
                    for(int i=0;i<labels.length;i++)labels[i]=(i+1)+" 个应用";
                    Panels.choose(h,"首屏应用数",labels,Math.min(labels.length,draft.homeSize)-1,i->{
                        if(draft.pins.size()>i+1){h.toast("已有 "+draft.pins.size()+" 个首屏标记，请先取消部分标记");return;}
                        draft.homeSize=i+1;changed();
                    });
                });
                panel.option("系统夹上限",draft.systemLimit+" 个",()->{
                    Panels.choose(h,"系统夹上限",new String[]{"0 个 · 不归集","1 个","2 个","3 个"},draft.systemLimit,n->{
                        draft.systemLimit=n;changed();
                    });
                });
                panel.text("系统夹上限对所有屏生效。设为 0 时不建系统夹。按系统工具、系统生活、系统服务的顺序收纳。锁定页不变。");
            }
        }
        panel.section("排序与屏数");
        if(draft.mode==COLOR){
            panel.option("起始颜色",draft.firstColor<0?"默认渐变":Palette.NAMES[draft.firstColor],
                ()->Panels.color(h,draft.firstColor,n->{draft.firstColor=n;changed();}));
            panel.text("按应用图标主色渐变。同色入夹时每夹最多 9 个图标，常用应用紧跟所在色夹。");
        }else{
            panel.option("收纳方式",STYLES[draft.packing],()->Panels.choose(h,"收纳方式",STYLES,draft.packing,n->{draft.packing=n;changed();}));
            panel.option("常用排序",ORDERS[draft.order],()->Panels.choose(h,"常用排序",ORDERS,draft.order,n->{draft.order=n;changed();}));
            panel.text("常用排序只调整手动标为「常用」的应用。频率按从本桌面打开的次数计算。");
        }
        panel.option("屏幕数量",draft.target==0?"自动紧凑":"最多 "+draft.target+" 屏",()->{
            String[] labels=new String[16];labels[0]="自动紧凑";
            for(int i=1;i<labels.length;i++)labels[i]="最多 "+i+" 屏";
            Panels.choose(h,"屏幕数量",labels,draft.target,n->{draft.target=n;changed();});
        });
        panel.text("独立页和锁定页也计入屏数。首屏应用数是散放目标，不含文件夹和夹旁直达。空间不足时会自动调整，手动标记的首屏应用保留。");
        panel.section("底栏");
        panel.action("恢复进入整理时的底栏",()->dock(original.dock));
        panel.action("选用系统常用应用",()->{
            List<Board.Tile> cells=new ArrayList<>();
            for(String id:h.systemDock())cells.add(new Board.Tile(id));
            if(cells.isEmpty()){h.toast("未发现可放入底栏的系统应用");return;}
            dock(cells);
        });
        if(!draft.rules.isEmpty()){
            panel.section("单独设置的文件夹 · "+draft.rules.size());
            for(Rule r:new ArrayList<>(draft.rules))panel.action(r.name+"  ·  "+folderLabel(r.outside)+"     移除规则",()->{
                draft.rules.remove(r);changed();
            });
        }
        if(!draft.hidden.isEmpty())panel.action("将回收区的 "+draft.hidden.size()+" 个应用全部移回桌面",()->{
            draft.hidden.clear();changed();
        });
    }
    private void dock(List<Board.Tile> cells){
        for(Board.Tile tile:cells)for(String id:tile.ids){
            if(draft.protectedApp(id)){h.toast("底栏应用在保留页内，请先解除保留");return;}
            if(!h.apps.containsKey(id)){h.toast("应用已变化，请重新选择");return;}
        }
        draft.stageDock(cells);
        h.toast("已选择 "+cells.size()+" 个底栏位置，预览后生效");changed();
    }
    static String folderLabel(int n){return new String[]{"普通文件夹","左夹右一","左夹右二","左夹右三"}[n];}
}
