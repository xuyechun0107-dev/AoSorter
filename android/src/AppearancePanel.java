package com.aosorter.home;

import android.app.Dialog;
import android.graphics.*;
import android.view.*;
import android.widget.*;
import java.util.*;

/** Edit a private appearance draft; back, swipe down and Cancel discard it. */
final class AppearancePanel {
    private final Home h;
    private final Appearance draft;
    private final Panels.Sheet sheet;
    private static final int[] SOURCES={Appearance.SYSTEM,Appearance.PHOTO,Appearance.SOLID,Appearance.SOFT};
    private final LinearLayout background,surface,bar,swatches,detail,effect,options,amount;
    private final TextView dim,caption,explanation,level,amountName;
    private final LinearLayout preview,dock;
    private final SeekBar slider,strength;
    private FrameLayout content;
    private View underneath;
    private int wasVisible;
    private Dialog window;
    private Bitmap photo;
    private boolean busy;
    private int d(int n){return h.dp(n);}

    AppearancePanel(Home home,Appearance initial){
        h=home;draft=initial;photo=h.photo;
        sheet=new Panels.Sheet(h,"桌面外观");
        // Keep a real preview visible on compact displays; extra controls scroll in the sheet.
        sheet.reservedTopDp=165;
        sheet.cancel.setVisibility(View.VISIBLE);
        sheet.done.setOnClickListener(v->{
            if(busy)return;
            if(draft.background==Appearance.PHOTO&&photo==null){h.choosePhoto(this);return;}
            h.saveAppearance(this,draft,photo);
        });
        // Use the launcher's own window for the preview. The OS can draw the user's
        // live wallpaper there without exposing a bitmap or granting storage access.
        preview=h.row(true);preview.setGravity(Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);
        preview.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        caption=h.label("",13,Home.WHITE,true);caption.setGravity(Gravity.CENTER);
        caption.setBackground(h.box(0x540b111c,18));caption.setPadding(d(13),0,d(13),0);
        preview.addView(caption,-2,d(29));h.space(preview,12);
        dock=h.row(false);dock.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams dockLP=h.fill(d(72));dockLP.setMargins(d(18),0,d(18),d(18));
        preview.addView(dock,dockLP);
        List<Board.Tile> cells=new ArrayList<>();
        if(h.layout.board!=null){
            cells.addAll(h.layout.board.dock);
            if(cells.isEmpty())for(Board.Tile t:h.layout.board.pages.get(0)){
                if(cells.size()==4)break;
                cells.add(t);
            }
        }
        for(Board.Tile item:cells){
            Home.App app=h.apps.get(item.id());if(app==null)continue;
            FrameLayout slot=new FrameLayout(h);
            View icon=item.folder()?Glass.folder(h,item,d(46)):h.icon(app);
            slot.addView(icon,new FrameLayout.LayoutParams(d(46),d(46),Gravity.CENTER));
            dock.addView(slot,h.share(-1));
        }
        sheet.section("桌面背景");
        LinearLayout wallpaper=sheet.group();
        background=setting(wallpaper,"壁纸");
        detail=h.row(true);wallpaper.addView(detail,h.fill(-2));
        swatches=h.row(false);
        options=h.row(true);wallpaper.addView(options,h.fill(-2));OrganizerUI.divider(h,options,14);
        LinearLayout effects=OrganizerUI.field(h,0,"桌面效果");h.space(effects,10);
        effect=h.row(false);effects.addView(effect,h.share(d(34)));options.addView(effects,h.fill(d(52)));
        amount=h.row(true);options.addView(amount,h.fill(-2));OrganizerUI.divider(h,amount,14);
        LinearLayout intensity=OrganizerUI.field(h,0,"强度");amountName=(TextView)intensity.getChildAt(0);
        level=percent();strength=slider(intensity,"桌面效果强度",1,100,draft.strength,level,true);
        amount.addView(intensity,h.fill(d(46)));
        LinearLayout dark=OrganizerUI.field(h,0,"调暗");dim=percent();
        slider=slider(dark,"壁纸调暗程度",0,70,draft.dim,dim,false);
        OrganizerUI.append(h,wallpaper,dark,48,14);
        sheet.section("界面样式");
        LinearLayout controls=sheet.group();
        surface=setting(controls,"底栏与文件夹");
        bar=setting(controls,"状态栏");
        explanation=Panels.note(h,"");sheet.body.addView(explanation,h.fill(-2));
        sheet.action("恢复默认外观",()->{
            if(busy)return;
            draft.background=Appearance.SYSTEM;draft.surface=Appearance.GLASS;draft.customBar=true;
            draft.frost=false;draft.strength=48;draft.color=0;draft.dim=0;
            slider.setProgress(0);strength.setProgress(48);paint();
        });
    }
    private TextView percent(){
        TextView v=h.label("",14,Home.MUTED,false);v.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
        return v;
    }
    private SeekBar slider(LinearLayout row,String label,int min,int max,int value,TextView number,boolean fog){
        h.space(row,8);
        SeekBar v=new SeekBar(h);v.setMin(min);v.setMax(max);v.setProgress(value);v.setContentDescription(label);
        v.setProgressTintList(android.content.res.ColorStateList.valueOf(Home.BLUE));
        v.setThumbTintList(android.content.res.ColorStateList.valueOf(Home.BLUE));
        row.addView(v,h.share(d(44)));row.addView(number,d(43),-1);
        v.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onProgressChanged(SeekBar view,int n,boolean user){
                if(!user||busy)return;
                if(fog)draft.strength=n;else draft.dim=n;
                number.setText(n+"%");h.previewWallpaper(AppearancePanel.this,draft,photo,true);
            }
            public void onStartTrackingTouch(SeekBar view){}
            public void onStopTrackingTouch(SeekBar view){}
        });
        return v;
    }
    private LinearLayout setting(LinearLayout group,String title){
        LinearLayout row=OrganizerUI.field(h,0,title);h.space(row,10);
        LinearLayout options=h.row(false);row.addView(options,h.share(d(34)));
        OrganizerUI.append(h,group,row,52,14);
        return options;
    }
    private void paint(){
        dim.setText(draft.dim+"%");level.setText(draft.strength+"%");
        h.previewWallpaper(this,draft,photo,false);
        dock.setBackground(new Glass(h,Glass.DOCK,draft.surface));
        for(int i=0;i<dock.getChildCount();i++){
            View icon=((FrameLayout)dock.getChildAt(i)).getChildAt(0);
            if(icon instanceof LinearLayout)icon.setBackground(new Glass(h,Glass.FOLDER,draft.surface));
        }
        int selected=0;
        for(int i=0;i<SOURCES.length;i++)if(SOURCES[i]==draft.background)selected=i;
        OrganizerUI.segments(h,background,new String[]{"系统壁纸","照片","纯色","柔光"},selected,index->{
            if(busy)return;
            int n=SOURCES[index];
            if(n==Appearance.PHOTO&&photo==null){h.choosePhoto(this);return;}
            draft.background=n;paint();
        });
        detail.removeAllViews();
        if(draft.background==Appearance.SOLID){
            swatches.removeAllViews();swatches.setPadding(d(10),0,d(10),d(5));
            for(int i=0;i<Appearance.COLORS.length;i++){
                int n=i;
                FrameLayout hit=new FrameLayout(h);hit.setContentDescription(Appearance.SWATCHES[i]);
                hit.setSelected(n==draft.color);hit.setOnClickListener(v->{if(!busy){draft.color=n;paint();}});
                ImageView circle=new ImageView(h);circle.setScaleType(ImageView.ScaleType.CENTER);
                circle.setBackground(h.box(Appearance.COLORS[i],20));
                if(n==draft.color)circle.setImageDrawable(OrganizerUI.symbol(h,OrganizerUI.CHECK,Home.WHITE,21));
                hit.addView(circle,new FrameLayout.LayoutParams(d(34),d(34),Gravity.CENTER));
                swatches.addView(hit,h.share(d(44)));
            }
            detail.addView(swatches,h.fill(-2));
        }else if(draft.background==Appearance.PHOTO){
            detail.addView(Panels.action(h,"选择其他照片",()->{if(!busy)h.choosePhoto(this);}),h.fill(d(44)));
        }
        OrganizerUI.segments(h,surface,new String[]{"毛玻璃","透明","实色"},draft.surface,n->{
            if(!busy){draft.surface=n;paint();}
        });
        OrganizerUI.segments(h,bar,new String[]{"iPhone 风格","系统原生"},draft.customBar?0:1,n->{
            if(!busy){draft.customBar=n==0;paint();}
        });
        refreshEffect();
    }
    void refreshEffect(){
        boolean system=draft.background==Appearance.SYSTEM;
        boolean supported=draft.background==Appearance.PHOTO||system;
        boolean mist=system&&!h.canBlurSystem();
        String kind=mist?"雾面":"玻璃虚化";
        String label=new String[]{"内置柔光","系统壁纸","纯色 · "+Appearance.SWATCHES[draft.color],"我的照片"}[draft.background];
        caption.setText(supported?label+" · "+(draft.frost?kind:"清晰"):label);
        options.setVisibility(supported?View.VISIBLE:View.GONE);
        amount.setVisibility(draft.usesFrost()?View.VISIBLE:View.GONE);
        amountName.setText(mist?"雾面强度":"虚化强度");
        OrganizerUI.segments(h,effect,new String[]{"清晰",kind},draft.frost?1:0,n->{
            if(busy)return;
            draft.frost=n==1;paint();
        });
        String note;
        if(system){
            if(!draft.frost)note="在系统设置中更换主屏壁纸，桌面会自动跟随。";
            else note=mist?"此设备使用半透明雾面。选择照片可虚化背景。":"仅虚化系统壁纸，图标保持清晰。";
        }else if(draft.background==Appearance.PHOTO)note="照片仅用于本桌面，切换外观不会改变相册原图。";
        else if(draft.background==Appearance.SOFT)note="柔光是内置渐变背景。想显示手机壁纸，请选「系统壁纸」。";
        else note="纯色仅用于本桌面。";
        if(draft.background!=Appearance.PHOTO&&h.photo!=null)note+=" 保存后会移除应用内的照片副本。";
        explanation.setText(note+"\n"+(draft.customBar?DesktopStatus.pullHint():"从顶部下滑，由系统处理通知和快捷设置。"));
    }
    void busy(boolean value){
        busy=value;sheet.done.setEnabled(!value);slider.setEnabled(!value);strength.setEnabled(!value);
        sheet.done.setText(value?"稍候":"完成");
    }
    void selected(Bitmap selected){photo=selected;draft.background=Appearance.PHOTO;paint();}
    void open(){
        content=h.findViewById(android.R.id.content);
        underneath=content.getChildAt(0);wasVisible=underneath.getVisibility();
        underneath.setVisibility(View.INVISIBLE);
        content.addView(preview,new FrameLayout.LayoutParams(-1,-1,Gravity.TOP));
        sheet.root.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            int room=content.getHeight()-content.getPaddingTop()-content.getPaddingBottom()-(b-t);
            FrameLayout.LayoutParams lp=(FrameLayout.LayoutParams)preview.getLayoutParams();
            if(lp.bottomMargin!=b-t){lp.bottomMargin=b-t;preview.setLayoutParams(lp);}
            dock.setVisibility(room>=d(99)&&dock.getChildCount()>0?View.VISIBLE:View.GONE);
            caption.setVisibility(room>=d(139)||room>=d(52)&&dock.getVisibility()==View.GONE?View.VISIBLE:View.GONE);
        });
        paint();window=sheet.open(0f,this::restore);
    }
    private void restore(){
        if(underneath==null)return;
        content.removeView(preview);underneath.setVisibility(wasVisible);underneath=null;
        h.endAppearancePreview(this);
    }
    boolean showing(){return window!=null&&window.isShowing();}
    void close(){sheet.close();restore();}
}
