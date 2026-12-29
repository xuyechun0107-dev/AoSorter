package com.aosorter.home;

import android.app.KeyguardManager;
import android.content.*;
import android.os.*;
import android.view.*;
import android.widget.*;

/** One optional hint at first use and one after becoming HOME on affected devices. */
final class HomeSetup {
    private static final String PREVIEW="previewShown", DEFAULT="defaultShown";
    private final Home h;
    private final SharedPreferences prefs;
    private final StartupSettings settings;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final Runnable show=this::offer,hide=this::dismiss;
    private boolean active;
    private View notice;
    private Panels.Sheet sheet;

    HomeSetup(Home home){
        h=home;
        prefs=h.getSharedPreferences("home-setup",Context.MODE_PRIVATE);
        settings=new StartupSettings(h,StartupSettings.Brand.identify(Build.BRAND,Build.MANUFACTURER));
    }
    private boolean seen(String key){return prefs.getBoolean(key,false);}
    private void mark(boolean home){
        SharedPreferences.Editor edit=prefs.edit().putBoolean(PREVIEW,true);
        if(home)edit.putBoolean(DEFAULT,true);
        edit.apply();
    }
    void resume(){
        active=true;
        if(sheet!=null)draw();
        else ready();
    }
    void ready(){
        if(active&&notice==null&&sheet==null&&!seen(DEFAULT)){
            main.removeCallbacks(show);
            main.postDelayed(show,650);
        }
    }
    void pause(){active=false;dismiss();}
    boolean visible(){return notice!=null;}
    void dismiss(){
        main.removeCallbacks(show);main.removeCallbacks(hide);
        if(notice!=null&&notice.getParent() instanceof ViewGroup)((ViewGroup)notice.getParent()).removeView(notice);
        notice=null;
    }
    static boolean needsHint(boolean home,StartupSettings.Brand brand,StartupSettings.Restriction state){
        return !home||state==StartupSettings.Restriction.RESTRICTED||brand!=StartupSettings.Brand.ANDROID;
    }
    private void offer(){
        if(!active||notice!=null||sheet!=null||!h.idleForHint()||h.isFinishing()||h.isDestroyed())return;
        KeyguardManager lock=h.getSystemService(KeyguardManager.class);
        if(lock!=null&&lock.isKeyguardLocked())return;
        boolean home=h.isDefault();
        if(seen(home?DEFAULT:PREVIEW))return;
        StartupSettings.Restriction restriction=StartupSettings.background(h);
        if(!needsHint(home,settings.brand,restriction))return;
        LinearLayout card=h.row(false);
        card.setBackground(h.box(Home.WHITE,18));card.setElevation(h.dp(8));card.setPadding(h.dp(12),0,h.dp(4),0);
        card.addView(OrganizerUI.mark(h,OrganizerUI.HOME,36),h.dp(36),h.dp(36));h.space(card,10);
        LinearLayout lines=h.row(true);
        boolean limited=restriction==StartupSettings.Restriction.RESTRICTED;
        TextView title=h.label(!home?"将 AoSorter 设为默认桌面":limited?"系统限制了后台运行":"清理后回到原厂桌面？",15,Home.INK,true);
        TextView detail=h.label(home?"查看「"+settings.brand.label+"」设置":"点此设置，也可以先试用",13,Home.BLUE,false);
        OrganizerUI.fit(title,12,15);OrganizerUI.fit(detail,11,13);
        lines.addView(title,h.fill(h.dp(24)));lines.addView(detail,h.fill(h.dp(22)));
        card.addView(lines,h.share(-2));
        card.addView(OrganizerUI.iconButton(h,"关闭桌面设置提示",OrganizerUI.CLEAR,20,this::dismiss),h.dp(44),h.dp(44));
        card.setOnClickListener(v->open());card.setFocusable(true);
        FrameLayout.LayoutParams pos=new FrameLayout.LayoutParams(
            Math.min(h.dp(420),h.getResources().getDisplayMetrics().widthPixels-h.dp(24)),h.dp(68),Gravity.TOP|Gravity.CENTER_HORIZONTAL);
        pos.topMargin=h.dp(50);
        ((ViewGroup)h.getWindow().getDecorView()).addView(card,pos);
        notice=card;mark(home);main.postDelayed(hide,12000);
    }
    void chooseHome(){
        if(!settings.home())h.toast("请在系统设置中搜索「默认桌面」");
    }
    void open(){
        if(sheet!=null)return;
        dismiss();
        sheet=new Panels.Sheet(h,"桌面运行设置");
        draw();
        sheet.open(.34f,()->sheet=null);
    }
    private void message(String text){
        TextView note=Panels.note(h,text);
        note.setTextSize(15);note.setTextColor(Home.INK);
        note.setPadding(h.dp(14),h.dp(12),h.dp(14),h.dp(12));
        sheet.group().addView(note,h.fill(-2));
    }
    private void primary(String label,Runnable action){
        h.space(sheet.body,10);
        sheet.body.addView(OrganizerUI.primary(h,label,action),h.fill(h.dp(48)));
    }
    private void appInfo(){
        if(!settings.app())h.toast("请在设置的应用列表中打开「AoSorter 桌面」");
    }
    private void draw(){
        sheet.body.removeAllViews();
        boolean home=h.isDefault();
        mark(home);
        StartupSettings.Restriction background=StartupSettings.background(h);
        OrganizerUI.value(h,sheet.group(),OrganizerUI.HOME,"默认桌面","选择默认桌面",this::chooseHome)
            .setText(home?"AoSorter":"未选择本应用");
        LinearLayout row=OrganizerUI.field(h,OrganizerUI.SLIDERS,"系统后台运行");
        TextView status=h.label(background.text,15,background==StartupSettings.Restriction.RESTRICTED?OrganizerUI.RED:Home.MUTED,false);
        status.setGravity(Gravity.CENTER_VERTICAL|Gravity.END);row.addView(status,h.share(-1));h.space(row,14);
        OrganizerUI.append(h,sheet.group(),row,50,51);
        if(!home){
            sheet.text("目前可以试用。想按主页键就回到这里，请在系统的默认桌面中选择「AoSorter 桌面」。部分机型不允许更换桌面。");
            primary("选择默认桌面",this::chooseHome);
        }
        if(background==StartupSettings.Restriction.RESTRICTED){
            sheet.text("系统限制了 AoSorter 在后台运行。可在应用信息的电池设置中查看。");
        }
        StartupSettings.Brand brand=settings.brand;
        boolean smartisan=brand==StartupSettings.Brand.SMARTISAN;
        boolean generic=brand==StartupSettings.Brand.ANDROID;
        sheet.section(brand==StartupSettings.Brand.ANDROID?"清理后回到原厂桌面？":brand.label+"  ·  需到系统确认");
        Intent direct=settings.startup();
        message(direct==null?brand.steps:"进入「"+brand.label+"」后找到「AoSorter 桌面」。"+
            (brand==StartupSettings.Brand.HUAWEI||brand==StartupSettings.Brand.HONOR?
                "按需改为手动管理，允许自启动和后台活动。":"允许它自启动。"));
        if(smartisan||generic){
            if(home)primary("打开 AoSorter 应用信息",this::appInfo);
            else sheet.action("打开 AoSorter 应用信息",this::appInfo);
        }else{
            Runnable launch=()->{if(!settings.open(direct))h.toast("请在系统设置中搜索「"+brand.label+"」");};
            String label=direct==null?"打开系统设置":"打开"+brand.label;
            if(home)primary(label,launch);else sheet.action(label,launch);
            h.space(sheet.body,10);
            sheet.action("打开 AoSorter 应用信息",this::appInfo);
        }
        if(!generic)sheet.text("应用无法读取这个开关。即使上方显示「未受限」，仍可能需要单独设置。桌面正常可跳过。");
        if(smartisan){
            Intent memory=settings.memory();
            sheet.section("仍会被清理？");
            message("在「手机管理 → 内存清理」中点 AoSorter 桌面，选「后台常驻」。列表里没有就跳过，无需点击清理。");
            if(memory!=null)sheet.action("查看后台常驻设置",()->{
                if(!settings.open(memory))h.toast("请打开手机管理的「内存清理」");
            });
        }
        sheet.text("设置后按主页键试试。不同系统的菜单可能略有不同，放宽后台限制可能增加耗电。");
    }
}
