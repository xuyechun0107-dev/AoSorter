package com.aosorter.home;

import android.view.*;
import android.widget.*;
import java.util.function.*;

/** Miniature pages for comparison, locking, page swaps and reviewing a backup. */
final class PagePanel {
    private final Home h;
    private final Panels.Sheet panel;
    private final Board work;
    private final int current;
    private final BiConsumer<Board,Integer> change;
    private final boolean editable;
    private int selected=-1;

    PagePanel(Home home,String title,Board board,int page,boolean editable,BiConsumer<Board,Integer> handler){
        h=home;work=board.copy();current=page;this.editable=editable;change=handler;
        panel=new Panels.Sheet(h,title);
    }
    private int d(int px){return h.dp(px);}
    void open(){draw();panel.open();}
    private void draw(){
        panel.body.removeAllViews();
        int count=work.entries().size()-work.shelf.size();
        panel.text(work.pages.size()+" 屏 · "+count+" 个图标 · 底栏 "+work.dock.size()+" · 回收区 "+work.shelf.size());
        if(editable)panel.text(selected<0?"点缩略图跳转。锁定后，重新排版和拖动都不会改动这一屏。":"再点另一屏的「交换」，两屏即可调换位置。");
        LinearLayout line=null;
        for(int i=0;i<work.pages.size();i++){
            if(i%2==0){line=h.row(false);panel.body.addView(line,h.fill(-2));h.space(panel.body,10);}
            else h.space(line,8);
            line.addView(card(i),h.share(-2));
        }
        if(work.pages.size()%2!=0){h.space(line,8);line.addView(new Space(h),h.share(1));}
        if(!work.dock.isEmpty()){
            panel.section("底栏");
            LinearLayout dock=h.row(false);dock.setGravity(Gravity.CENTER);dock.setBackground(h.box(0xffe5e5ea,16));
            for(Board.Tile t:work.dock){
                FrameLayout frame=new FrameLayout(h);
                Home.App app=h.apps.get(t.id());
                if(app!=null)frame.addView(t.folder()?Glass.folder(h,t,d(34)):h.icon(app),new FrameLayout.LayoutParams(d(34),d(34),Gravity.CENTER));
                dock.addView(frame,h.share(-1));
            }
            panel.body.addView(dock,h.fill(d(54)));
        }
        if(editable&&!work.locked.isEmpty())panel.action("解除全部页面锁定",()->{
            work.locked.clear();changed(current);
        });
    }
    private void changed(int p){panel.close();if(change!=null)change.accept(work,p);}
    private LinearLayout card(int p){
        boolean locked=work.locked.contains(p);
        LinearLayout card=h.row(true);
        android.graphics.drawable.GradientDrawable bg=h.box(p==current||selected==p?Home.LIGHT:Home.WHITE,17);
        if(p==current||selected==p)bg.setStroke(d(1),Home.BLUE);card.setBackground(bg);
        card.setPadding(d(6),d(4),d(6),d(6));
        String subtitle=work.titles.getOrDefault(p,p==0?"首屏":"");
        String label="第 "+(p+1)+" 屏"+(subtitle.isEmpty()?"":" · "+subtitle);
        TextView page=h.label(label,13,Home.INK,true);page.setGravity(Gravity.CENTER);
        card.addView(page,h.fill(d(34)));
        LinearLayout contents=h.row(true);LinearLayout row=null;
        for(int i=0;i<work.capacity;i++){
            if(i%4==0){row=h.row(false);contents.addView(row,h.fill(d(29)));}
            if(i>=work.pages.get(p).size()){row.addView(new Space(h),h.share(-1));continue;}
            Board.Tile t=work.pages.get(p).get(i);
            FrameLayout cell=new FrameLayout(h);
            if(t.folder()){
                LinearLayout mini=h.row(true);mini.setBackground(h.box(0xffd3d6df,5));mini.setPadding(d(2),d(2),d(2),d(2));
                for(int y=0;y<2;y++){
                    LinearLayout r=h.row(false);
                    for(int x=0;x<2;x++){
                        int n=y*2+x;
                        Home.App app=n<t.ids.size()?h.apps.get(t.ids.get(n)):null;
                        r.addView(app!=null?h.icon(app):new Space(h),h.share(-1));
                    }
                    mini.addView(r,new LinearLayout.LayoutParams(-1,0,1));
                }
                cell.addView(mini,new FrameLayout.LayoutParams(d(22),d(22),Gravity.CENTER));
            }else{
                Home.App app=h.apps.get(t.id());
                if(app!=null)cell.addView(h.icon(app),new FrameLayout.LayoutParams(d(22),d(22),Gravity.CENTER));
            }
            row.addView(cell,h.share(-1));
        }
        contents.setContentDescription("查看第 "+(p+1)+" 屏");
        contents.setOnClickListener(v->{
            if(change!=null){changed(p);return;}
            StringBuilder body=new StringBuilder();
            for(Board.Tile t:work.pages.get(p)){
                if(t.folder())body.append("【").append(t.name).append("】");
                for(String id:t.ids)if(h.apps.containsKey(id))body.append(h.apps.get(id).name).append("  ");
                body.append("\n");
            }
            h.alert().setTitle(label).setMessage(body.toString()).setPositiveButton("返回",null).show();
        });
        card.addView(contents,h.fill(-2));
        if(editable){
            h.space(card,6);LinearLayout tools=h.row(false);
            TextView lock=h.button(locked?"已锁定":"锁定",locked,()->{
                if(work.pages.get(p).isEmpty()){h.toast("空屏不能锁定");return;}
                if(!work.locked.remove(p))work.locked.add(p);
                changed(p);
            });
            lock.setContentDescription((locked?"解锁":"锁定")+"第 "+(p+1)+" 屏");
            lock.setTextSize(12);lock.setPadding(0,0,0,0);
            if(!locked)lock.setBackground(h.box(Home.GROUPED,13));tools.addView(lock,h.share(d(36)));
            h.space(tools,3);
            TextView swap=h.button(p==selected?"取消":"交换",p==selected,()->{
                if(selected<0||selected==p){selected=selected==p?-1:p;draw();return;}
                if(work.movePage(selected,p))changed(p);
            });
            swap.setContentDescription("交换第 "+(p+1)+" 屏");swap.setTextSize(12);swap.setPadding(0,0,0,0);
            swap.setEnabled(!locked&&work.pages.size()>1);swap.setAlpha(swap.isEnabled()?1:.35f);
            tools.addView(swap,h.share(d(36)));card.addView(tools,h.fill(-2));
        }
        return card;
    }
}
