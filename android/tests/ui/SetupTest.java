package com.aosorter.home;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Looper;
import android.provider.Settings;
import android.view.*;
import android.widget.TextView;
import java.util.concurrent.TimeUnit;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.*;
import org.robolectric.shadows.*;
import static org.junit.Assert.*;
import static com.aosorter.home.StartupSettings.Brand.*;
import static com.aosorter.home.StartupSettings.Restriction.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={29,35},manifest=Config.NONE,qualifiers="zh-rCN-w360dp-h720dp-xhdpi")
@LooperMode(LooperMode.Mode.PAUSED)
public class SetupTest {
    public static class TestHome extends Home {
        boolean home,ready;
        @Override void refresh(){}
        @Override boolean isDefault(){return home;}
        @Override boolean idleForHint(){return ready;}
        @Override public void startActivity(Intent intent){
            if("reject.page".equals(intent.getComponent().getPackageName()))throw new SecurityException();
            super.startActivity(intent);
        }
    }
    private ActivityController<TestHome> activity;
    private TestHome h;
    @Before public void setup(){
        ShadowBuild.setBrand("SMARTISAN");
        activity=Robolectric.buildActivity(TestHome.class).setup();
        h=activity.get();
        h.ready=true;
    }
    @After public void end(){activity.pause().stop().destroy();}
    private void waitForUi(){Shadows.shadowOf(Looper.getMainLooper()).idleFor(900,TimeUnit.MILLISECONDS);}
    private View item(View view,String text){
        if(view.getVisibility()!=View.VISIBLE)return null;
        if(text.equals(view.getContentDescription())||view instanceof TextView&&text.contentEquals(((TextView)view).getText()))return view;
        if(view instanceof ViewGroup){
            ViewGroup group=(ViewGroup)view;
            for(int i=0;i<group.getChildCount();i++){
                View child=item(group.getChildAt(i),text);
                if(child!=null)return child;
            }
        }
        return null;
    }
    private View hint(String text){return item(h.getWindow().getDecorView(),text);}
    private void tapHint(String text){
        View target=hint(text);
        assertNotNull(text,target);
        while(!target.isClickable()&&target.getParent() instanceof View)target=(View)target.getParent();
        assertTrue(target.performClick());waitForUi();
    }
    private View field(String text){return item(ShadowDialog.getLatestDialog().getWindow().getDecorView(),text);}
    private Intent next(){return Shadows.shadowOf(h).getNextStartedActivity();}
    private ActivityInfo register(Intent request,String pkg,String name,boolean system){
        ActivityInfo info=new ActivityInfo();info.packageName=pkg;info.name=name;info.enabled=true;info.exported=true;
        info.applicationInfo=new ApplicationInfo();info.applicationInfo.packageName=pkg;info.applicationInfo.enabled=true;
        if(system)info.applicationInfo.flags=ApplicationInfo.FLAG_SYSTEM;
        ResolveInfo target=new ResolveInfo();target.activityInfo=info;target.isDefault=true;
        Shadows.shadowOf(h.getPackageManager()).addResolveInfoForIntent(request,target);
        return info;
    }
    @Test public void brandAliasesAndPriority(){
        assertEquals(SMARTISAN,identify("SMARTISAN","deltainno"));
        for(String brand:new String[]{"Redmi","POCO","Xiaomi"})assertEquals(XIAOMI,identify(brand,null));
        for(String brand:new String[]{"oppo","realme","OnePlus"})assertEquals(COLOR_OS,identify(brand,null));
        assertEquals(VIVO,identify("iQOO",null));assertEquals(VIVO,identify(null,"vivo"));
        assertEquals(HONOR,identify("Honor","Huawei"));assertEquals(HUAWEI,identify(null,"HUAWEI"));
        assertEquals(SAMSUNG,identify("SAMSUNG",null));assertEquals(ANDROID,identify("google","unknown"));
        assertEquals(ANDROID,identify(null,null));assertEquals(ANDROID,identify("notxiaomi","custom"));
        assertTrue(HomeSetup.needsHint(false,ANDROID,NORMAL));
        assertFalse(HomeSetup.needsHint(true,ANDROID,NORMAL));
        assertFalse(HomeSetup.needsHint(true,ANDROID,UNKNOWN));
        assertTrue(HomeSetup.needsHint(true,ANDROID,RESTRICTED));
        assertTrue(HomeSetup.needsHint(true,SMARTISAN,NORMAL));
    }
    @Test public void onlySystemExportedEnabledActivities(){
        ActivityInfo a=new ActivityInfo();
        assertFalse(StartupSettings.systemPage(null));assertFalse(StartupSettings.systemPage(a));
        a.exported=true;a.enabled=true;a.applicationInfo=new ApplicationInfo();a.applicationInfo.enabled=true;
        assertFalse(StartupSettings.systemPage(a));a.applicationInfo.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;
        assertTrue(StartupSettings.systemPage(a));a.exported=false;assertFalse(StartupSettings.systemPage(a));
        a.exported=true;a.enabled=false;assertFalse(StartupSettings.systemPage(a));
        a.enabled=true;a.applicationInfo.enabled=false;assertFalse(StartupSettings.systemPage(a));
    }
    @Test public void firstUseAndFirstDefaultHaveSeparateOneTimePrompts(){
        waitForUi();
        assertTrue(h.setupVisible());assertNull(next());
        assertTrue(hint("关闭桌面设置提示").performClick());assertFalse(h.setupVisible());
        activity.pause().resume();waitForUi();assertFalse(h.setupVisible());
        h.home=true;
        activity.pause().resume();waitForUi();
        assertTrue(h.setupVisible());assertNotNull(hint("查看「应用自启动」设置"));
        tapHint("清理后回到原厂桌面？");
        assertFalse(h.setupVisible());assertNotNull(field("应用自启动  ·  需到系统确认"));
        assertNotNull(field("打开 AoSorter 应用信息"));assertNull(next());
        assertTrue(field("完成").performClick());waitForUi();
        activity.pause().resume();waitForUi();assertFalse(h.setupVisible());
        activity.recreate();h=activity.get();h.home=true;h.ready=true;waitForUi();
        assertFalse(h.setupVisible());assertNull(next());
    }
    @Test public void staleHintsCannotInterruptEditingOrOtherApps(){
        h.ready=false;waitForUi();assertFalse(h.setupVisible());
        h.ready=true;
        activity.pause();waitForUi();assertFalse(h.setupVisible());
        activity.resume();waitForUi();assertTrue(h.setupVisible());
        Shadows.shadowOf(Looper.getMainLooper()).idleFor(13,TimeUnit.SECONDS);
        assertFalse(h.setupVisible());assertNull(next());
    }
    @Test public void restrictedStateIsSeparateFromVendorStatusAndRefreshesOnReturn(){
        h.home=true;
        ShadowActivityManager manager=Shadows.shadowOf(h.getSystemService(ActivityManager.class));
        manager.setBackgroundRestricted(true);waitForUi();
        tapHint("系统限制了后台运行");
        assertNotNull(field("受限"));assertNotNull(field("应用自启动  ·  需到系统确认"));
        activity.pause();manager.setBackgroundRestricted(false);h.home=false;activity.resume();waitForUi();
        assertNotNull(field("未受限"));assertNotNull(field("未选择本应用"));
        assertNotNull(field("应用自启动  ·  需到系统确认"));assertNull(field("已开启"));assertNull(next());
    }
    @Test public void appDetailsAreExplicitAndOnlyForThisPackage(){
        Intent request=new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.fromParts("package",h.getPackageName(),null));
        register(request,"third.party","Decoy",false);
        register(request,"com.android.settings","Details",true);
        StartupSettings route=new StartupSettings(h,SMARTISAN);
        assertTrue(route.app());Intent opened=next();
        assertEquals("com.android.settings",opened.getComponent().getPackageName());
        assertEquals(request.getData(),opened.getData());assertEquals(request.getAction(),opened.getAction());
        assertNull(next());
    }
    @Test public void missingOrBlockedDestinationFallsBackToSystemSettings(){
        Intent blocked=new Intent().setClassName("reject.page","Unavailable");
        register(blocked,"reject.page","Unavailable",true);
        register(new Intent(Settings.ACTION_SETTINGS),"com.android.settings","Main",true);
        StartupSettings route=new StartupSettings(h,VIVO);
        assertNull(route.startup());assertNull(route.memory());assertTrue(route.open(blocked));
        assertEquals(Settings.ACTION_SETTINGS,next().getAction());
        assertTrue(route.home());assertEquals(Settings.ACTION_SETTINGS,next().getAction());
        assertNull(next());
    }
    @Test public void vendorPageMustExistMatchAndAllowAccess(){
        String pkg="com.miui.securitycenter",activity="com.miui.permcenter.autostart.AutoStartManagementActivity";
        Intent page=new Intent().setClassName(pkg,activity);
        StartupSettings route=new StartupSettings(h,XIAOMI);
        assertNull(route.startup());assertNull(route.memory());
        ActivityInfo info=register(page,pkg,activity,true);
        info.permission="example.private.PERMISSION";
        assertNull(route.startup());
        info.permission=null;
        assertNotNull(route.startup());assertTrue(route.open(route.startup()));
        assertEquals(page.getComponent(),next().getComponent());assertNull(next());
    }
    @Test public void memoryManagerIsOptionalAndOnlyVisibleForItsOwnSystem(){
        String pkg="com.smartisanos.security",name="com.smartisanos.clearmemory.ManagerApplicationsRunningActivity";
        Intent page=new Intent().setClassName(pkg,name);
        StartupSettings vendor=new StartupSettings(h,SMARTISAN);
        assertNull(vendor.memory());
        register(page,pkg,name,true);
        assertNull(new StartupSettings(h,ANDROID).memory());
        assertNotNull(vendor.memory());assertNull(next());
        assertTrue(vendor.open(vendor.memory()));
        Intent opened=next();assertEquals(page.getComponent(),opened.getComponent());
        assertNull(opened.getExtras());assertNull(opened.getData());assertNull(next());
    }
    @Test public void noSystemSettingsDoesNotOpenAnUntrustedHandler(){
        register(new Intent(Settings.ACTION_SETTINGS),"third.party","Decoy",false);
        StartupSettings route=new StartupSettings(h,ANDROID);
        assertFalse(route.open(null));assertFalse(route.home());assertFalse(route.app());assertNull(next());
    }
}
