package com.aosorter.home;

import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.security.GeneralSecurityException;
import java.text.DateFormat;
import java.util.Date;
import java.util.concurrent.*;

/** All view and state changes happen on the main thread. No background service or notification access. */
final class SoftwareUpdates {
    static final long DAY=TimeUnit.DAYS.toMillis(1), RETRY=TimeUnit.HOURS.toMillis(1);
    private final Home h;
    private final SharedPreferences prefs;
    private final boolean enabled;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private final Runnable checkWhenDue=this::automatic;
    private final Runnable hideNotice=this::dismissHint;
    private final Runnable retryNotice=this::hint;
    private boolean active,closed,checking,downloading,loaded,manual,ready;
    private UpdateFeed next;
    private String problem;
    private Panels.Sheet sheet;
    private View notice;
    private Future<?> transfer;
    private int serial;
    SoftwareUpdates(Home activity){
        h=activity;
        prefs=h.getSharedPreferences("software-updates",Context.MODE_PRIVATE);
        enabled=UpdateFeed.PACKAGE.equals(h.getPackageName())&&
            h.checkSelfPermission(android.Manifest.permission.INTERNET)==PackageManager.PERMISSION_GRANTED;
    }
    private boolean auto(){return enabled&&prefs.getBoolean("automatic",true);}
    static long delay(long now,long success,long attempt){
        long wait=0;
        if(success>0&&now>=success)wait=DAY-(now-success);
        if(attempt>0&&now>=attempt)wait=Math.max(wait,RETRY-(now-attempt));
        return Math.max(0,wait);
    }
    private long due(){
        return delay(System.currentTimeMillis(),prefs.getLong("success",0),prefs.getLong("attempt",0));
    }
    private void schedule(long wait){
        main.removeCallbacks(checkWhenDue);
        if(active&&auto()&&!closed)main.postDelayed(checkWhenDue,Math.max(wait,1000));
    }
    void resume(){
        active=true;
        if(enabled&&!loaded&&!checking)check(false,true);
        if(sheet!=null)draw();
        schedule(3000);
    }
    void pause(){active=false;main.removeCallbacks(checkWhenDue);main.removeCallbacks(retryNotice);dismissHint();}
    void close(){
        closed=true;pause();cancelTransfer();
        main.removeCallbacksAndMessages(null);
        io.shutdownNow();
    }
    private void automatic(){
        if(!active||!auto()||closed)return;
        if(checking||downloading||sheet!=null){schedule(5000);return;}
        long wait=due();
        if(wait==0)check(false,false);
        else{hint();schedule(wait);}
    }
    private void check(boolean user,boolean localOnly){
        if(!enabled||closed||downloading)return;
        if(checking){if(user)manual=true;return;}
        if(!localOnly&&!user&&!auto())return;
        checking=true;manual=user;problem=null;
        String cached=localOnly?prefs.getString("feed",null):null;
        if(!localOnly)prefs.edit().putLong("attempt",System.currentTimeMillis()).apply();
        draw();
        io.execute(()->{
            try{
                String text=localOnly?cached:UpdateClient.fetch();
                UpdateFeed result=text==null?null:new UpdateClient(h).check(text);
                UpdateProvider.prune(h,result==null?null:result.sha256);
                main.post(()->checked(localOnly,text,result,null));
            }catch(GeneralSecurityException|android.util.MalformedJsonException bad){
                main.post(()->checked(localOnly,null,null,"更新信息未通过验证，请稍后重试。"));
            }catch(Exception failed){
                main.post(()->checked(localOnly,null,null,"无法检查更新，请检查网络后重试。"));
            }
        });
    }
    private void discardOffer(){
        dismissHint();
        next=null;ready=false;
        prefs.edit().remove("feed").remove("success").apply();
    }
    private void checked(boolean localOnly,String text,UpdateFeed result,String error){
        if(closed)return;
        checking=false;loaded=true;
        if(localOnly){
            next=result;
            if(error!=null||(text!=null&&result==null))prefs.edit().remove("feed").remove("success").remove("attempt").apply();
            if(manual){check(true,false);return;}
        }else if(error==null){
            if(next==null||result==null||!result.sha256.equals(next.sha256))ready=false;
            next=result;
            SharedPreferences.Editor edit=prefs.edit().putLong("success",System.currentTimeMillis());
            if(next==null)edit.remove("feed");else edit.putString("feed",text);
            edit.apply();
        }else{
            discardOffer();
            if(manual||sheet!=null)problem=error;
        }
        if(sheet!=null&&next!=null)seen();
        draw();
        if(!localOnly){if(!manual&&error==null)hint();schedule(due());}
        manual=false;
    }
    String label(){return next==null?"软件更新":"软件更新  ·  "+next.version+" 可用";}
    private void seen(){prefs.edit().putInt("seen",next.code).apply();}
    boolean showingHint(){return notice!=null;}
    private void hint(){
        if(next==null||!auto()||!active||notice!=null||sheet!=null||prefs.getInt("seen",0)>=next.code)return;
        main.removeCallbacks(retryNotice);
        if(h.setupVisible()){main.postDelayed(retryNotice,12000);return;}
        if(!h.idleForHint())return;
        LinearLayout view=h.row(false);
        view.setBackground(h.box(Home.WHITE,18));view.setElevation(h.dp(9));
        view.setPadding(h.dp(12),0,h.dp(4),0);
        ImageView icon=new ImageView(h);icon.setImageDrawable(h.getApplicationInfo().loadIcon(h.getPackageManager()));
        view.addView(icon,h.dp(38),h.dp(38));h.space(view,10);
        LinearLayout labels=h.row(true);
        labels.addView(h.label("AoSorter "+next.version+" 可更新",15,Home.INK,true),h.fill(h.dp(23)));
        labels.addView(h.label("点此查看更新内容",13,Home.MUTED,false),h.fill(h.dp(21)));
        view.addView(labels,h.share(-2));
        view.addView(OrganizerUI.iconButton(h,"稍后再说",OrganizerUI.CLEAR,20,this::dismissHint),h.dp(44),h.dp(44));
        view.setOnClickListener(v->open());view.setFocusable(true);
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(
            Math.min(h.dp(420),h.getResources().getDisplayMetrics().widthPixels-h.dp(24)),h.dp(66),Gravity.TOP|Gravity.CENTER_HORIZONTAL);
        lp.topMargin=h.dp(52);
        ((ViewGroup)h.getWindow().getDecorView()).addView(view,lp);
        notice=view;seen();main.postDelayed(hideNotice,8000);
    }
    void dismissHint(){
        main.removeCallbacks(hideNotice);
        if(notice!=null&&notice.getParent() instanceof ViewGroup)((ViewGroup)notice.getParent()).removeView(notice);
        notice=null;
    }
    void open(){
        dismissHint();
        if(closed||sheet!=null)return;
        if(next!=null)seen();
        sheet=new Panels.Sheet(h,"软件更新");
        draw();
        sheet.open(.34f,()->{sheet=null;cancelTransfer();});
    }
    private void draw(){
        if(sheet==null||closed)return;
        Panels.Sheet panel=sheet;
        panel.scroll.scrollTo(0,0);
        panel.body.removeAllViews();
        ImageView icon=new ImageView(h);
        icon.setImageDrawable(h.getApplicationInfo().loadIcon(h.getPackageManager()));
        panel.body.addView(icon,h.dp(54),h.dp(54));
        TextView title=h.label(h.helpTitle(),19,Home.INK,true);title.setGravity(Gravity.CENTER);
        panel.body.addView(title,h.fill(h.dp(38)));
        if(!enabled){panel.text("这是独立签名的源码构建，不连接官网更新服务。请使用原签名构建新版本。");return;}
        long success=prefs.getLong("success",0);
        String status=checking?"正在检查更新…":downloading?"正在下载并核验安装包…":
            next!=null?(ready?"安装包已验证":"发现新版本 "+next.version):success>0?"已是最新版本":"尚未检查更新";
        if(problem!=null)status=problem;
        TextView label=Panels.note(h,status);label.setGravity(Gravity.CENTER);
        label.setTextColor(problem!=null?OrganizerUI.RED:next!=null?Home.BLUE:Home.MUTED);
        label.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        panel.body.addView(label,h.fill(-2));
        if(next!=null){
            panel.section("版本 "+next.version+"  ·  "+android.text.format.Formatter.formatShortFileSize(h,next.size));
            TextView notes=Panels.note(h,next.notes);notes.setTextSize(15);notes.setTextColor(Home.INK);
            notes.setPadding(h.dp(14),h.dp(12),h.dp(14),h.dp(12));
            panel.group().addView(notes,h.fill(-2));
            panel.text("安装会重启桌面，请先保存编辑。");
        }
        if(downloading)panel.action("取消下载",()->{cancelTransfer();draw();});
        else if(!checking){
            if(next!=null){
                String action=!ready?"下载更新":canInstall()?"安装更新":"允许安装此来源的应用";
                TextView primary=OrganizerUI.primary(h,action,()->{
                    if(!ready)download(false);
                    else if(canInstall())confirmInstall();
                    else permission();
                });
                panel.body.addView(primary,h.fill(h.dp(48)));h.space(panel.body,10);
            }
            panel.action("检查更新",()->check(true,false));
        }
        if(success>0)panel.text("上次检查  "+DateFormat.getDateTimeInstance(DateFormat.SHORT,DateFormat.SHORT).format(new Date(success)));
        LinearLayout row=OrganizerUI.field(h,0,"自动检查更新");
        row.addView(new Space(h),h.share(1));
        Switch toggle=new Switch(h);toggle.setContentDescription("自动检查更新");toggle.setChecked(auto());
        toggle.setOnCheckedChangeListener((button,on)->{
            prefs.edit().putBoolean("automatic",on).apply();
            if(on)schedule(1000);else main.removeCallbacks(checkWhenDue);
        });
        row.setOnClickListener(v->toggle.toggle());row.addView(toggle,-2,-1);
        OrganizerUI.append(h,panel.group(),row,52,14);
        panel.text("使用桌面时每天检查一次并提醒新版。不会上传应用列表或布局，下载和安装都需确认。");
        panel.action("查看官网更新记录",()->visit());
    }
    private boolean canInstall(){
        try{return h.getPackageManager().canRequestPackageInstalls();}
        catch(RuntimeException e){return false;}
    }
    private void permission(){
        Panels.confirm(h,"允许 AoSorter 安装更新？","在系统设置中允许此来源，返回后点「安装更新」。你也可以从官网下载，并在浏览器中安装。","前往设置",()->{
            try{h.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.fromParts("package",h.getPackageName(),null)));}
            catch(SecurityException|ActivityNotFoundException e){problem="无法打开安装设置，请从官网更新。";draw();}
        });
    }
    private void confirmInstall(){
        Panels.confirm(h,"安装 AoSorter "+next.version+"？","安装将重启桌面，未保存的编辑会丢失。已保存的布局和备份会保留。","继续安装",()->download(true));
    }
    private void cancelTransfer(){
        serial++;
        if(transfer!=null)transfer.cancel(true);
        transfer=null;downloading=false;
    }
    private void download(boolean install){
        if(next==null||checking||downloading||closed||sheet==null)return;
        UpdateFeed item=next;
        int ticket=++serial;
        downloading=true;problem=null;draw();
        transfer=io.submit(()->{
            String error=null;
            boolean badPackage=false;
            try{new UpdateClient(h).prepare(item);}
            catch(GeneralSecurityException bad){badPackage=true;error="安装包校验失败，已停止安装。请重新检查更新。";}
            catch(Exception failed){error="下载未完成，请检查网络及可用空间后重试。";}
            String result=error;
            boolean invalid=badPackage;
            main.post(()->{
                if(closed||ticket!=serial||sheet==null)return;
                downloading=false;transfer=null;problem=result;ready=result==null;
                if(invalid)discardOffer();
                draw();
                if(install&&ready&&active&&next==item&&canInstall())install(item);
            });
        });
    }
    private void install(UpdateFeed item){
        Uri uri=UpdateProvider.uri(item.sha256);
        Intent intent=new Intent(Intent.ACTION_VIEW).setDataAndType(uri,UpdateProvider.TYPE)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        intent.setClipData(ClipData.newRawUri("AoSorter",uri));
        try{
            for(ResolveInfo entry:h.getPackageManager().queryIntentActivities(intent,PackageManager.MATCH_DEFAULT_ONLY|PackageManager.MATCH_SYSTEM_ONLY)){
                ActivityInfo target=entry.activityInfo;
                if(target==null||!target.exported||target.applicationInfo==null||!AppActions.system(target.applicationInfo))continue;
                h.startActivity(intent.setClassName(target.packageName,target.name));return;
            }
        }catch(ActivityNotFoundException|SecurityException ignored){}
        problem="找不到可用的系统安装器，请从官网更新。";draw();
    }
    private void visit(){
        try{h.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://sorter.aoke.work/#android-updates")).addCategory(Intent.CATEGORY_BROWSABLE));}
        catch(ActivityNotFoundException|SecurityException e){h.toast("请在浏览器打开 sorter.aoke.work");}
    }
}
