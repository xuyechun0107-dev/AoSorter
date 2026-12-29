package com.aosorter.home;

import android.app.*;
import android.content.*;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.graphics.*;
import android.graphics.drawable.ColorDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.lang.reflect.Field;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.*;
import org.robolectric.shadows.ShadowDialog;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={29,35},manifest=Config.NONE,qualifiers="zh-rCN-w432dp-h892dp-xhdpi")
@LooperMode(LooperMode.Mode.PAUSED)
public class TouchTest {
    public static class MockHome extends Home {
        final List<Boolean> panelRequests=new ArrayList<>();
        boolean acceptPanel=true;
        @Override void refresh(){}
        @Override boolean isDefault(){return true;}
        @Override boolean tryPanel(String method){
            panelRequests.add(method.equals("expandSettingsPanel"));
            return acceptPanel;
        }
    }
    private MockHome h;
    private Workspace w;
    private ActivityController<MockHome> activity;
    private long downTime;
    private static void idle(int ms){Shadows.shadowOf(Looper.getMainLooper()).idleFor(ms,TimeUnit.MILLISECONDS);}
    private static void draw(View view,int width,int height){
        view.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),
                     View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));
        view.layout(0,0,width,height);
    }
    private void frame(){
        idle(25);
        draw(h.findViewById(android.R.id.content),h.dp(432),h.dp(892));
    }
    @Before public void setup()throws Exception{
        activity=Robolectric.buildActivity(MockHome.class).setup();
        h=activity.get();
        Field f=Home.class.getDeclaredField("loading");f.setAccessible(true);f.setBoolean(h,false);
        String[] cats={"办公","摄影","出行","购物"};
        for(int i=0;i<40;i++){
            Home.App app=new Home.App();
            app.id="key"+i;app.name="demo"+i;app.target=new ComponentName("test.demo"+i,"test.App");
            app.auto=cats[i%4];app.icon=new ColorDrawable(Color.rgb(i,135,110));
            h.apps.put(app.id,app);h.broad.put(app.auto,app.auto);h.categories.add(app.auto);
        }
        h.layout=new Layout();h.layout.homeSize=8;
        for(int i=0;i<8;i++)h.layout.mark("key"+i,true,h.capacity());
        h.layout.accept(Arrangement.arrange(h.layout,h.details(),h.broad,h.capacity()));
        h.showDesktop(0);frame();w=(Workspace)((ViewGroup)h.findViewById(android.R.id.content)).getChildAt(0);
    }
    @After public void tearDown(){activity.pause().stop().destroy();}
    private static View find(View v,String title){
        if(v.getVisibility()!=View.VISIBLE)return null;
        if(title.contentEquals(String.valueOf(v.getContentDescription()))||
           v instanceof TextView && title.contentEquals(((TextView)v).getText()))return v;
        if(v instanceof ViewGroup)for(int i=0;i<((ViewGroup)v).getChildCount();i++){
            View item=find(((ViewGroup)v).getChildAt(i),title);if(item!=null)return item;
        }
        return null;
    }
    private View get(String title){
        View v=find(h.findViewById(android.R.id.content),title);
        assertNotNull("missing: "+title,v);return v;
    }
    private Point center(View v){
        int[] a=new int[2],b=new int[2];w.getLocationOnScreen(b);v.getLocationOnScreen(a);
        return new Point(a[0]-b[0]+v.getWidth()/2,a[1]-b[1]+v.getHeight()/2);
    }
    private void event(int type,Point p){
        if(type==MotionEvent.ACTION_DOWN)downTime=SystemClock.uptimeMillis();
        MotionEvent e=MotionEvent.obtain(downTime,SystemClock.uptimeMillis(),type,p.x,p.y,0);
        w.dispatchTouchEvent(e);e.recycle();frame();
    }
    private void hold(Point p){
        event(MotionEvent.ACTION_DOWN,p);idle(ViewConfiguration.getLongPressTimeout()+80);frame();
        assertTrue(w.editing());
    }
    private void go(String s){assertTrue(get(s).performClick());frame();}
    private List<Board.Tile> first(){return h.layout.board.pages.get(0);}
    private void normal(){
        assertFalse(w.editing());
        for(String title:Arrays.asList("整理","完成","取消","整理桌面","预览布局","全部应用","一键分类","移动图标"))
            assertNull(title,find(w,title));
    }
    @Test public void sixRowsFitBetweenStatusAndSearch()throws Exception{
        Layout fresh=new Layout();fresh.restore("{}");
        fresh.favorites.addAll(Arrays.asList("key36","key37","key38","key39"));
        h.reconcile(fresh);h.layout=fresh;h.showDesktop(0);frame();
        assertEquals(24,first().size());
        View content=h.findViewById(android.R.id.content);
        for(int[] size:new int[][]{{432,912},{360,696},{320,544}}){
            draw(content,h.dp(size[0]),h.dp(size[1]));normal();
            Set<Integer> columns=new HashSet<>(),rows=new HashSet<>();
            View search=get("搜索应用"),dock=get("demo36");
            int aboveSearch=center(search).y-search.getHeight()/2;
            for(Board.Tile tile:first()){
                ViewGroup cell=(ViewGroup)get(h.apps.get(tile.id()).name);
                assertTrue(cell.isClickable());
                Point p=center(cell);columns.add(p.x);rows.add(p.y);
                View icon=cell.getChildAt(0);
                int top=center(icon).y-icon.getHeight()/2;
                assertTrue("clipped icon at width "+size[0],top>=0);
                if(tile==first().get(0))assertTrue("extra top gap "+top,top<=h.dp(20));
                assertTrue("last row overlaps search",p.y+cell.getHeight()/2<=aboveSearch);
            }
            assertEquals(4,columns.size());assertEquals(6,rows.size());
            assertTrue(center(dock).y-dock.getHeight()/2>=center(search).y+search.getHeight()/2);
            assertTrue(center(dock).y+dock.getHeight()/2<=w.getHeight());
        }
    }
    @Test @Config(sdk=29) public void returnToHomeHonorsStatusStyleAndHidesNavigation(){
        View decor=h.getWindow().getDecorView();
        decor.setSystemUiVisibility(0);h.onWindowFocusChanged(true);
        int flags=decor.getSystemUiVisibility();
        assertTrue((flags&View.SYSTEM_UI_FLAG_HIDE_NAVIGATION)!=0);
        assertTrue((flags&View.SYSTEM_UI_FLAG_IMMERSIVE)!=0);
        assertTrue((flags&View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN)!=0);
        assertTrue((flags&View.SYSTEM_UI_FLAG_FULLSCREEN)!=0);
        h.appearance.customBar=false;h.chrome(false);
        assertTrue((decor.getSystemUiVisibility()&View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN)!=0);
        assertEquals(0,decor.getSystemUiVisibility()&View.SYSTEM_UI_FLAG_FULLSCREEN);
        pressAndRelease("demo0");go("页面");
        assertTrue((panel().getSystemUiVisibility()&View.SYSTEM_UI_FLAG_HIDE_NAVIGATION)!=0);
        inPanel("完成");go("取消");normal();
    }
    @Test public void moveFirstIconToLastRowAndCancel(){
        Layout fresh=new Layout();
        fresh.packing=Layout.FLAT;
        fresh.favorites.addAll(Arrays.asList("key36","key37","key38","key39"));
        h.reconcile(fresh);h.layout=fresh;h.showDesktop(0);frame();
        String before=fresh.snapshot();
        String source=first().get(0).id(),target=first().get(23).id();
        String name=h.apps.get(source).name;
        pressAndRelease(name);
        dragCell(name,center(get(h.apps.get(target).name)),0);
        assertEquals(source,w.pendingBoard().pages.get(0).get(23).id());
        assertEquals(fresh.favorites,w.pendingBoard().dockIds());
        go("取消");normal();assertEquals(before,h.layout.snapshot());
    }
    @Test public void editToolbarOnlyAfterHold(){
        normal();
        Point blank=new Point(w.getWidth()/2,h.dp(520));
        event(0,blank);event(1,blank);normal();
        hold(blank);event(1,blank);
        assertTrue(center(get("整理")).x<w.getWidth()/3);
        go("整理");go("返回");assertTrue(w.editing());get("整理");
        go("取消");normal();
        Point icon=center(get("demo2"));hold(icon);event(1,icon);
        get("整理");go("完成");normal();
        h.showDesktop(1);frame();normal();
        h.showDesktop(0);frame();normal();
    }
    @Test public void coldStartWithSavedPagesAndNoIconsYet()throws Exception{
        String saved=h.layout.snapshot();
        h.getSharedPreferences("desktop",0).edit().putString("current",saved).commit();
        ActivityController<MockHome> cold=Robolectric.buildActivity(MockHome.class).setup();
        try {
            MockHome loaded=cold.get();
            assertEquals(saved,loaded.layout.snapshot());
            assertTrue(loaded.apps.isEmpty());
            assertNull(find(loaded.findViewById(android.R.id.content),"整理"));
            loaded.apps.putAll(h.apps);
            loaded.apps.remove("key1");
            loaded.layout.accept(loaded.layout.board.reconcile(loaded.apps.keySet(),loaded.capacity()));
            Field f=Home.class.getDeclaredField("loading");f.setAccessible(true);f.setBoolean(loaded,false);
            loaded.showDesktop(0);idle(60);
            assertNotNull(find(loaded.findViewById(android.R.id.content),"demo0"));
            assertNull(find(loaded.findViewById(android.R.id.content),"demo1"));
            assertEquals(saved,loaded.getSharedPreferences("desktop",0).getString("current",""));
        } finally {cold.pause().stop().destroy();}
    }
    @Test public void keepManualChangesWhenClosingPlanner(){
        String original=h.layout.snapshot();
        Point a=center(get("demo0"));hold(a);
        Point b=center(get("demo2"));event(2,b);event(1,b);
        go("整理");go("双类并排");go("预览布局");go("继续调整");go("返回");
        assertTrue(w.editing());
        assertEquals(original,h.layout.snapshot());
        assertEquals("key0",w.pendingBoard().pages.get(0).get(2).id());
        go("完成");normal();
        assertEquals(Layout.ROWS,h.layout.packing);assertEquals("key0",h.layout.board.pages.get(0).get(2).id());
    }
    @Test public void plannerPreviewCannotLaunchApp(){
        String prior=h.layout.snapshot();
        Point icon=center(get("demo0"));hold(icon);event(1,icon);
        go("整理");go("预览布局");go("第 1 屏");idle(220);frame();go("demo0");
        Dialog sheet=ShadowDialog.getLatestDialog();
        assertTrue(sheet.isShowing());View panel=sheet.getWindow().getDecorView();
        assertNotNull(find(panel,"常用"));assertNotNull(find(panel,"首屏"));
        find(panel,"常用").performClick();find(panel,"完成").performClick();frame();
        go("继续调整");go("返回");go("取消");normal();
        assertEquals(prior,h.layout.snapshot());
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void swipeAndCancel(){
        String prior=h.layout.snapshot();
        Point a=center(get("demo0")),b=center(get("demo3"));
        event(0,b);event(2,a);event(1,a);idle(250);
        assertEquals(1,w.page());go("第 1 屏");idle(220);
        hold(a);event(2,b);event(1,b);
        go("取消");assertEquals(prior,h.layout.snapshot());
    }
    private DesktopStatus desktopBar(){
        ViewGroup decor=(ViewGroup)h.getWindow().getDecorView();
        for(int i=0;i<decor.getChildCount();i++)if(decor.getChildAt(i) instanceof DesktopStatus)
            return (DesktopStatus)decor.getChildAt(i);
        throw new AssertionError("no desktop status view");
    }
    private boolean statusEvent(DesktopStatus bar,int action,int x,int y){
        if(action==MotionEvent.ACTION_DOWN)downTime=SystemClock.uptimeMillis();
        MotionEvent event=MotionEvent.obtain(downTime,SystemClock.uptimeMillis(),action,h.dp(x),h.dp(y),0);
        try{return bar.dispatchTouchEvent(event);}finally{event.recycle();}
    }
    @Test public void singlePullRequestsOneSystemPanelBasedOnTheStartingCorner(){
        activity.windowFocusChanged(true);
        DesktopStatus bar=desktopBar();
        bar.setVisibility(View.VISIBLE);draw(bar,h.dp(432),h.dp(38));
        assertTrue(statusEvent(bar,MotionEvent.ACTION_DOWN,25,1));
        statusEvent(bar,MotionEvent.ACTION_MOVE,26,22);
        statusEvent(bar,MotionEvent.ACTION_MOVE,25,181);
        statusEvent(bar,MotionEvent.ACTION_UP,22,264);
        assertEquals(Collections.singletonList(false),h.panelRequests);
        statusEvent(bar,MotionEvent.ACTION_DOWN,391,8);
        statusEvent(bar,MotionEvent.ACTION_UP,255,242);
        assertEquals(Arrays.asList(false,true),h.panelRequests);
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());normal();
    }
    @Test public void statusIgnoresTapsHorizontalGesturesCancellationAndNativeMode(){
        DesktopStatus bar=desktopBar();
        bar.setVisibility(View.VISIBLE);draw(bar,h.dp(432),h.dp(38));
        statusEvent(bar,MotionEvent.ACTION_DOWN,25,1);
        statusEvent(bar,MotionEvent.ACTION_UP,24,6);
        statusEvent(bar,MotionEvent.ACTION_DOWN,20,1);
        statusEvent(bar,MotionEvent.ACTION_MOVE,120,8);
        statusEvent(bar,MotionEvent.ACTION_UP,121,203);
        statusEvent(bar,MotionEvent.ACTION_DOWN,390,22);
        statusEvent(bar,MotionEvent.ACTION_CANCEL,390,200);
        statusEvent(bar,MotionEvent.ACTION_DOWN,399,27);
        statusEvent(bar,MotionEvent.ACTION_UP,399,2);
        h.appearance.customBar=false;h.chrome(false);
        assertFalse(statusEvent(bar,MotionEvent.ACTION_DOWN,390,1));
        statusEvent(bar,MotionEvent.ACTION_UP,390,160);
        assertTrue(h.panelRequests.isEmpty());normal();
    }
    @Test @Config(sdk=29) public void smartisanPro3UsesItsCombinedPanelFromBothCorners(){
        activity.windowFocusChanged(true);
        org.robolectric.shadows.ShadowBuild.setBrand("SMARTISAN");
        org.robolectric.shadows.ShadowBuild.setModel("DT1901A");
        assertTrue(DesktopStatus.unifiedPanel());
        DesktopStatus bar=desktopBar();
        bar.setVisibility(View.VISIBLE);draw(bar,h.dp(432),h.dp(38));
        for(int left:new int[]{40,378}){
            statusEvent(bar,MotionEvent.ACTION_DOWN,left,1);
            statusEvent(bar,MotionEvent.ACTION_MOVE,left,55);
            statusEvent(bar,MotionEvent.ACTION_UP,left,380);
            idle(150);
            activity.windowFocusChanged(false);activity.windowFocusChanged(true);
            bar.setVisibility(View.VISIBLE);
        }
        assertEquals(Arrays.asList(false,false),h.panelRequests);
        pressAndRelease("demo1");go("整理");go("桌面外观");
        assertTrue(DesktopStatus.pullHint().contains("面板底部"));
        inPanel("取消");go("返回");go("取消");normal();
        org.robolectric.shadows.ShadowBuild.setModel("other");
        assertFalse(DesktopStatus.unifiedPanel());
    }
    private void smartisanHome(){
        org.robolectric.shadows.ShadowBuild.setBrand("SMARTISAN");
        org.robolectric.shadows.ShadowBuild.setModel("DT1901A");
        activity.windowFocusChanged(true);
        assertTrue(h.hasWindowFocus());
    }
    @Test @Config(sdk=29) public void combinedPanelReleasesOnlyStatusAndRestoresOnFocus(){
        smartisanHome();
        View decor=h.getWindow().getDecorView();
        int full=decor.getSystemUiVisibility(),inPanel=full&~View.SYSTEM_UI_FLAG_FULLSCREEN;
        assertNotEquals(full,inPanel);
        assertNotEquals(0,inPanel&View.SYSTEM_UI_FLAG_HIDE_NAVIGATION);
        String start=h.layout.snapshot();
        for(int wait:new int[]{40,4500}){
            h.expandSystemPanel(false);
            assertEquals(inPanel,decor.getSystemUiVisibility());
            idle(160);
            activity.windowFocusChanged(false);
            assertEquals(inPanel,decor.getSystemUiVisibility());
            idle(wait);
            assertEquals(inPanel,decor.getSystemUiVisibility());
            activity.windowFocusChanged(true);
            assertEquals(full,decor.getSystemUiVisibility());
            activity.windowFocusChanged(false);
            assertEquals(full,decor.getSystemUiVisibility());
            activity.windowFocusChanged(true);
        }
        assertEquals(Arrays.asList(false,false),h.panelRequests);
        assertEquals(start,h.layout.snapshot());
    }
    @Test @Config(sdk=29) public void ignoredOrDeniedPanelRestoresHomeWithoutFocusChange(){
        smartisanHome();
        View decor=h.getWindow().getDecorView();
        int full=decor.getSystemUiVisibility();
        h.acceptPanel=false;h.expandSystemPanel(false);idle(160);
        assertEquals(full,decor.getSystemUiVisibility());
        activity.windowFocusChanged(false);assertEquals(full,decor.getSystemUiVisibility());
        activity.windowFocusChanged(true);
        h.acceptPanel=true;h.expandSystemPanel(false);idle(1500);
        assertEquals(full,decor.getSystemUiVisibility());
        activity.windowFocusChanged(false);assertEquals(full,decor.getSystemUiVisibility());
        activity.windowFocusChanged(true);
        h.expandSystemPanel(false);
        h.appearance.customBar=false;h.chrome(false);
        idle(160);
        activity.windowFocusChanged(false);activity.windowFocusChanged(true);
        assertEquals(0,decor.getSystemUiVisibility()&View.SYSTEM_UI_FLAG_FULLSCREEN);
        assertEquals(View.GONE,desktopBar().getVisibility());
        assertEquals(2,h.panelRequests.size());
    }
    @Test @Config(sdk=29) public void smartisanPullRunsOnceAndCancelsIfHomeLosesFocus(){
        smartisanHome();
        View decor=h.getWindow().getDecorView();
        int full=decor.getSystemUiVisibility();
        h.expandSystemPanel(false);activity.windowFocusChanged(false);
        idle(240);assertTrue(h.panelRequests.isEmpty());
        activity.windowFocusChanged(true);
        assertEquals(full,decor.getSystemUiVisibility());
        h.expandSystemPanel(false);h.expandSystemPanel(false);
        decor.dispatchSystemUiVisibilityChanged(0);
        assertEquals(Collections.singletonList(false),h.panelRequests);
        idle(150);
        assertEquals(Collections.singletonList(false),h.panelRequests);
        activity.windowFocusChanged(false);activity.windowFocusChanged(true);
        assertEquals(full,decor.getSystemUiVisibility());
    }
    @Test @Config(sdk=29) public void otherPhonesDoNotChangeFullscreenWhenLosingFocus(){
        activity.windowFocusChanged(true);
        assertFalse(DesktopStatus.unifiedPanel());
        View decor=h.getWindow().getDecorView();
        int full=decor.getSystemUiVisibility();
        h.expandSystemPanel(false);activity.windowFocusChanged(false);
        assertEquals(full,decor.getSystemUiVisibility());
        activity.windowFocusChanged(true);assertEquals(full,decor.getSystemUiVisibility());
        assertEquals(Collections.singletonList(false),h.panelRequests);
    }
    @Test public void reorderAndRestore()throws Exception{
        Point a=center(get("demo0"));hold(a);
        Point b=center(get("demo2"));event(2,b);event(1,b);go("完成");
        assertEquals("key0",first().get(2).id());
        assertEquals("key1",first().get(0).id());
        Layout saved=new Layout();
        saved.restore(h.getSharedPreferences("desktop",0).getString("current","{}"));
        assertEquals(h.layout.snapshot(),saved.snapshot());
        assertTrue(saved.board.complete(h.apps.keySet()));
    }
    @Test public void mergeOpenAndExtract(){
        Point a=center(get("demo0"));hold(a);
        Point b=center(get("demo1"));event(2,b);idle(600);event(1,b);go("完成");
        assertTrue(first().get(0).folder());assertEquals(2,first().get(0).ids.size());
        go("文件夹 新文件夹");
        a=center(get("demo1"));hold(a);
        Point edge=new Point(h.dp(54),h.dp(140));event(2,edge);event(1,edge);go("完成");
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        assertFalse(h.layout.board.find("key1").folder());
        assertFalse(h.layout.board.find("key0").folder());
    }
    @Test public void dragToNextAndNewPage(){
        Point a=center(get("demo0"));hold(a);
        Point edge=new Point(w.getWidth()-4,h.dp(120));
        event(2,edge);idle(650);frame();assertEquals(1,w.page());
        idle(920);frame();assertEquals(2,w.page());
        Point b=new Point(h.dp(50),h.dp(130));event(2,b);event(1,b);go("完成");
        assertEquals(3,h.layout.board.pages.size());
        assertEquals("key0",h.layout.board.pages.get(2).get(0).id());
        assertTrue(h.layout.board.complete(h.apps.keySet()));
    }
    @Test public void editDock(){
        Point a=center(get("demo0"));hold(a);
        Point dock=new Point(w.getWidth()/2,w.getHeight()-h.dp(48));
        event(2,dock);event(1,dock);go("完成");
        assertEquals(Collections.singletonList("key0"),h.layout.favorites);
        assertTrue(h.layout.board.complete(h.apps.keySet()));
    }
    private void pressAndRelease(String name){
        Point p=center(get(name));hold(p);event(1,p);
    }
    private void dragCell(String from,Point to,int pause){
        Point start=center(get(from));event(0,start);event(2,to);idle(pause);event(1,to);
    }
    @Test public void createDockFolderWithPauseAndExtract(){
        pressAndRelease("demo0");
        dragCell("demo0",new Point(w.getWidth()/2,w.getHeight()-h.dp(59)),0);
        dragCell("demo1",center(get("demo0")),580);
        get("文件夹 新文件夹");go("撤销");get("demo0");get("demo1");go("重做");
        dragCell("demo2",center(get("文件夹 新文件夹")),0);
        go("完成");normal();
        assertEquals(Arrays.asList("key0","key1","key2"),h.layout.favorites);
        assertEquals(1,h.layout.board.dock.size());
        go("文件夹 新文件夹");pressAndRelease("demo2");
        dragCell("demo2",new Point(w.getWidth()/2,w.getHeight()-h.dp(180)),0);
        go("完成");assertEquals(Arrays.asList("key0","key1"),h.layout.favorites);
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        assertNotNull(h.layout.board.find("key2"));
        go("文件夹 新文件夹");get("demo1");get("demo0");h.onBackPressed();frame();normal();
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void searchAndHomeGestures(){
        go("搜索应用");
        Dialog search=ShadowDialog.getLatestDialog();assertTrue(search.isShowing());
        View root=search.getWindow().getDecorView();
        assertNotNull(find(root,"打开 demo1"));
        find(root,"取消").performClick();frame();assertFalse(search.isShowing());normal();
        Point a=center(get("demo2")),b=new Point(h.dp(20),a.y);
        event(0,a);event(2,b);event(1,b);idle(250);frame();
        assertEquals(1,w.page());get("第 1 屏");
        idle(1800);frame();get("搜索应用");
        assertNull(find(w,"第 1 屏"));
        a=center(get("文件夹 办公"));b=new Point(a.x,a.y+h.dp(96));
        event(0,a);event(2,b);event(1,b);
        Dialog pulled=ShadowDialog.getLatestDialog();assertTrue(pulled.isShowing());
        assertNotNull(find(pulled.getWindow().getDecorView(),"打开 demo1"));
        pulled.dismiss();
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    private View panel(){
        // Dismissing a nested chooser leaves its parent sheet visible.
        List<Dialog> dialogs=ShadowDialog.getShownDialogs();
        for(int i=dialogs.size()-1;i>=0;i--){
            Dialog dialog=dialogs.get(i);
            if(dialog.isShowing())return dialog.getWindow().getDecorView();
        }
        throw new AssertionError("missing visible sheet");
    }
    private void inPanel(String title){
        View v=find(panel(),title);assertNotNull("sheet: "+title,v);assertTrue(v.performClick());frame();
    }
    @Test public void appearanceIsIndependentFromLayoutAndHonorsCancel(){
        String before=h.layout.snapshot();
        assertNull(find(w,"外观"));
        pressAndRelease("demo1");go("外观");
        inPanel("纯色");inPanel("暮紫");inPanel("透明");inPanel("系统原生");inPanel("取消");
        assertTrue(h.customStatus());assertEquals(Appearance.GLASS,h.appearance.surface);
        go("外观");inPanel("纯色");inPanel("暮紫");inPanel("透明");inPanel("系统原生");inPanel("完成");
        assertFalse(h.customStatus());assertEquals(Appearance.CLEAR,h.appearance.surface);
        assertNull(Glass.defocus(h,w));
        assertTrue(w.editing());assertEquals(before,h.layout.snapshot());
        SharedPreferences prefs=h.getSharedPreferences("desktop",0);
        Appearance saved=new Appearance(prefs);
        assertFalse(saved.customBar);assertEquals(4,saved.color);assertEquals(Appearance.SOLID,saved.background);
        go("整理");assertFalse(h.customStatus());go("桌面外观");
        inPanel("恢复默认外观");inPanel("完成");assertFalse(h.customStatus());
        h.onBackPressed();frame();assertTrue(h.customStatus());go("取消");normal();
        assertEquals(before,h.layout.snapshot());
        prefs.edit().clear().putBoolean("systemWallpaper",true).commit();
        assertEquals(Appearance.SYSTEM,new Appearance(prefs).background);
    }
    private boolean showingWallpaper(){
        return (h.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER)!=0;
    }
    private void checkOrganizerHeader(){
        View content=h.findViewById(android.R.id.content);
        assertNull(find(content,"整理桌面"));
        View back=get("返回"),appearance=get("桌面外观"),batch=get("多选"),menu=get("桌面设置");
        assertTrue(appearance.isClickable());
        assertEquals(center(back).y,center(appearance).y);
        assertEquals(center(appearance).y,center(batch).y);
        assertEquals(center(batch).y,center(menu).y);
        assertTrue(back.getRight()<=appearance.getLeft());
        assertEquals(appearance.getRight(),batch.getLeft());
        assertEquals(batch.getRight(),menu.getLeft());
        assertTrue(appearance.getHeight()>=h.dp(44));
        assertTrue(menu.getRight()<=content.getWidth());
        int gap=center(get("分区整理")).y-get("分区整理").getHeight()/2-center(appearance).y-appearance.getHeight()/2;
        assertTrue("unused title space: "+gap,gap>=0&&gap<=h.dp(10));
    }
    @Test public void helpUsesInstalledVersion()throws Exception{
        android.content.pm.PackageInfo info=h.getPackageManager().getPackageInfo(h.getPackageName(),0);
        info.versionName="1.2.3-test";
        Shadows.shadowOf(h.getPackageManager()).installPackage(info);
        pressAndRelease("demo1");go("整理");go("桌面设置");inPanel("使用说明");
        assertNotNull(find(panel(),"AoSorter 桌面 1.2.3-test"));
    }
    @Test public void setupSheetIsManualDuringOrganizingAndLeavesChoicesIntact(){
        String before=h.layout.snapshot();
        pressAndRelease("demo1");go("整理");go("常用优先");go("双类并排");
        go("桌面设置");inPanel("桌面运行设置");
        assertNotNull(find(panel(),"系统后台运行"));
        assertNotNull(find(panel(),"打开 AoSorter 应用信息"));
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
        inPanel("完成");get("预览布局");
        assertTrue(get("常用优先").isSelected());assertTrue(get("双类并排").isSelected());
        assertEquals(before,h.layout.snapshot());
    }
    @Test public void sourceBuildUpdateSheetRemainsOfflineAndKeepsTheEditor(){
        String before=h.layout.snapshot();
        pressAndRelease("demo1");go("整理");go("桌面设置");inPanel("软件更新");
        assertNotNull(find(panel(),"这是独立签名的源码构建，不连接官网更新服务。请使用原签名构建新版本。"));
        assertNull(find(panel(),"下载更新"));assertNull(find(panel(),"自动检查更新"));
        inPanel("完成");get("预览布局");
        assertEquals(before,h.layout.snapshot());
    }
    @Test public void organizerToolbarStaysVisibleAndAppearanceDoesNotInterruptSelection(){
        String before=h.layout.snapshot();
        pressAndRelease("demo1");go("整理");checkOrganizerHeader();
        go("桌面设置");assertNull(find(panel(),"桌面外观"));
        assertNotNull(find(panel(),"使用说明"));inPanel("取消");
        go("常用优先");go("双类并排");go("多选");go("选择 demo0");go("选择 demo1");
        go("桌面外观");
        assertEquals(0,ShadowDialog.getLatestDialog().getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_DIM_BEHIND);
        inPanel("纯色");inPanel("取消");
        get("批量设置  ·  已选 2 项");get("已选择 demo0");get("已选择 demo1");
        assertTrue(get("常用优先").isSelected());assertTrue(get("双类并排").isSelected());
        assertTrue(showingWallpaper());go("取消");
        int top=center(get("桌面外观")).y;
        go("首屏 8");idle(100);frame();
        assertTrue(center(get("分区整理")).y<top);
        assertEquals(top,center(get("桌面外观")).y);
        assertNull(find(h.findViewById(android.R.id.content),"整理桌面"));
        go("桌面外观");inPanel("透明");inPanel("完成");
        assertEquals(Appearance.CLEAR,h.appearance.surface);assertTrue(get("首屏 8").isSelected());
        assertEquals(top,center(get("桌面外观")).y);go("返回");go("取消");normal();
        assertEquals(before,h.layout.snapshot());
    }
    @Test public void freshAndLegacyDefaultsAreClearWithoutResettingCustomChoices(){
        SharedPreferences prefs=h.getSharedPreferences("desktop",0);
        assertTrue(showingWallpaper());
        Appearance first=new Appearance(prefs);
        assertEquals(Appearance.SYSTEM,first.background);assertFalse(first.frost);
        assertEquals(Color.TRANSPARENT,first.shade(false));assertEquals(Color.TRANSPARENT,first.mist(false));
        prefs.edit().putInt("wallpaperType",Appearance.SOFT).putInt("wallpaperDim",23)
            .putInt("desktopSurface",Appearance.CLEAR).putBoolean("desktopStatus",false).commit();
        Appearance migrated=new Appearance(prefs);
        assertEquals(Appearance.SYSTEM,migrated.background);assertEquals(0,migrated.dim);
        assertEquals(Appearance.CLEAR,migrated.surface);assertFalse(migrated.customBar);
        for(int id:new int[]{Appearance.SYSTEM,Appearance.SOLID,Appearance.PHOTO}){
            prefs.edit().putInt("wallpaperType",id).commit();
            Appearance existing=new Appearance(prefs);
            assertEquals(id,existing.background);assertEquals(23,existing.dim);
        }
        migrated.background=Appearance.SOFT;migrated.save(prefs);
        assertEquals(Appearance.SOFT,new Appearance(prefs).background);
    }
    @Test public void backgroundAndDockCanBeChangedSeparatelyAndReopened(){
        pressAndRelease("demo0");go("外观");
        assertTrue(find(panel(),"系统壁纸").isSelected());assertTrue(find(panel(),"清晰").isSelected());
        String secondary=h.canBlurSystem()?"玻璃虚化":"雾面";
        inPanel(secondary);inPanel("透明");inPanel("完成");
        assertTrue(h.appearance.usesFrost());assertTrue(showingWallpaper());
        assertEquals(Appearance.CLEAR,h.appearance.surface);
        assertTrue(Color.alpha(h.appearance.mist(false))>0);
        go("外观");assertTrue(find(panel(),secondary).isSelected());inPanel("毛玻璃");inPanel("完成");
        assertTrue(h.appearance.usesFrost());assertEquals(Appearance.GLASS,h.appearance.surface);
        go("外观");inPanel("清晰");assertNull(find(panel(),"桌面效果强度"));inPanel("完成");
        assertFalse(h.appearance.usesFrost());assertEquals(Appearance.GLASS,h.appearance.surface);
        assertEquals(Color.TRANSPARENT,h.appearance.mist(false));assertTrue(showingWallpaper());
        assertEquals(0,h.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_BLUR_BEHIND);
        go("取消");normal();
    }
    @Test public void realPreviewRevertsOnBackAndHomeWithoutSavingTheDraft(){
        String snapshot=h.layout.snapshot();
        pressAndRelease("demo0");go("外观");inPanel("纯色");assertFalse(showingWallpaper());
        assertEquals(View.INVISIBLE,w.getVisibility());assertNull(find(panel(),"桌面效果"));
        inPanel("系统壁纸");assertTrue(showingWallpaper());inPanel("柔光");assertFalse(showingWallpaper());
        ShadowDialog.getLatestDialog().cancel();frame();
        assertEquals(View.VISIBLE,w.getVisibility());assertTrue(showingWallpaper());assertTrue(w.editing());
        go("外观");inPanel("纯色");inPanel("青绿");
        h.onNewIntent(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME));frame();
        assertTrue(showingWallpaper());assertEquals(View.VISIBLE,w.getVisibility());normal();
        assertEquals(snapshot,h.layout.snapshot());
        assertEquals(1,((FrameLayout)h.findViewById(android.R.id.content)).getChildCount());
    }
    @Test @Config(sdk=35) public void systemBlurChangesDuringPreviewKeepTheDraftAndClearTheWindowFlag()throws Exception{
        // Model a compositor turning blur off and back on (e.g. battery saver).
        Field owner=Home.class.getDeclaredField("wallpaper");owner.setAccessible(true);
        DesktopWallpaper wall=(DesktopWallpaper)owner.get(h);
        Field callback=DesktopWallpaper.class.getDeclaredField("blurChanges");callback.setAccessible(true);
        @SuppressWarnings("unchecked")
        java.util.function.Consumer<Boolean> changed=(java.util.function.Consumer<Boolean>)callback.get(wall);
        int blur=WindowManager.LayoutParams.FLAG_BLUR_BEHIND;
        changed.accept(true);frame();
        pressAndRelease("demo0");go("外观");inPanel("透明");inPanel("玻璃虚化");
        assertTrue(showingWallpaper());
        assertEquals(blur,h.getWindow().getAttributes().flags&blur);
        assertTrue(h.getWindow().getAttributes().getBlurBehindRadius()>0);
        changed.accept(false);frame();
        assertTrue(find(panel(),"雾面").isSelected());
        assertTrue(find(panel(),"透明").isSelected());
        assertEquals(0,h.getWindow().getAttributes().flags&blur);
        assertEquals(0,h.getWindow().getAttributes().getBlurBehindRadius());
        changed.accept(true);frame();
        assertTrue(find(panel(),"玻璃虚化").isSelected());
        assertTrue(h.getWindow().getAttributes().getBlurBehindRadius()>0);
        inPanel("纯色");assertFalse(showingWallpaper());
        assertEquals(0,h.getWindow().getAttributes().flags&blur);
        inPanel("系统壁纸");assertEquals(blur,h.getWindow().getAttributes().flags&blur);
        inPanel("取消");assertTrue(showingWallpaper());
        assertEquals(0,h.getWindow().getAttributes().getBlurBehindRadius());
        assertEquals(Appearance.GLASS,h.appearance.surface);assertFalse(h.appearance.usesFrost());
        go("取消");normal();
    }
    @Test public void wallpaperStrengthAndDimmingHaveIndependentLimitsAndSurviveClearMode(){
        SharedPreferences prefs=h.getSharedPreferences("desktop",0);
        prefs.edit().putInt("wallpaperStrength",140).putInt("wallpaperDim",-5)
            .putBoolean("wallpaperFrost",true).putInt("desktopSurface",Appearance.FLAT).commit();
        Appearance a=new Appearance(prefs);
        assertEquals(100,a.strength);assertEquals(0,a.dim);
        assertTrue(Color.alpha(a.mist(false))>0);assertEquals(Color.TRANSPARENT,a.shade(false));
        a.strength=73;a.dim=28;a.frost=false;a.save(prefs);
        a=new Appearance(prefs);
        assertEquals(73,a.strength);assertEquals(28,a.dim);
        assertEquals(Color.TRANSPARENT,a.mist(false));assertTrue(Color.alpha(a.shade(false))>0);
        a.frost=true;
        assertTrue(Color.alpha(a.mist(false))>Color.alpha(a.mist(true)));
        assertEquals(Appearance.FLAT,a.surface);
        prefs.edit().putInt("wallpaperStrength",0).putInt("wallpaperDim",100).commit();
        a=new Appearance(prefs);assertEquals(1,a.strength);assertEquals(70,a.dim);
    }
    @Test public void childWindowsNeverTakeOverTheWallpaper(){
        Dialog child=new Dialog(h);
        child.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        h.applyNavigation(child.getWindow());
        assertEquals(0,child.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        assertTrue(showingWallpaper());
    }
    @Test public void photoBlurNeverOverwritesTheOriginal(){
        Bitmap image=Bitmap.createBitmap(48,96,Bitmap.Config.ARGB_8888);
        image.eraseColor(Color.RED);image.setPixel(23,47,Color.YELLOW);
        Bitmap secondary=Glass.frostedPhoto(image);
        assertNotSame(image,secondary);assertEquals(240,secondary.getHeight());assertFalse(image.isRecycled());
        assertEquals(Color.YELLOW,image.getPixel(23,47));
        h.photo=image;pressAndRelease("demo0");go("外观");inPanel("照片");
        assertFalse(showingWallpaper());inPanel("玻璃虚化");assertNotNull(find(panel(),"桌面效果强度"));
        inPanel("清晰");inPanel("取消");assertTrue(showingWallpaper());
        assertEquals(Color.YELLOW,image.getPixel(23,47));assertFalse(image.isRecycled());
    }
    @Test public void shelfMoveViaDesktopMinusIsReversibleAndNeverStartsAnActivity(){
        String before=h.layout.snapshot();
        pressAndRelease("demo0");
        Point p=center(get("demo0"));event(0,p);event(1,p);
        inPanel("移出桌面");assertNull(find(w,"demo0"));assertEquals(before,h.layout.snapshot());
        assertTrue(w.pendingBoard().shelf.contains("key0"));
        go("撤销");get("demo0");go("重做");go("完成");
        assertTrue(h.layout.hidden.contains("key0"));assertFalse(h.layout.pins.contains("key0"));
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void photoPickerRequestsOnlyOneLocalImageAndCancelKeepsAppearance(){
        String before=h.layout.snapshot();
        pressAndRelease("demo1");go("外观");inPanel("照片");
        Intent request=Shadows.shadowOf(h).getNextStartedActivity();
        assertEquals(Intent.ACTION_OPEN_DOCUMENT,request.getAction());
        assertEquals("image/*",request.getType());assertTrue(request.hasCategory(Intent.CATEGORY_OPENABLE));
        assertTrue(request.getBooleanExtra(Intent.EXTRA_LOCAL_ONLY,false));
        assertFalse(request.getBooleanExtra(Intent.EXTRA_ALLOW_MULTIPLE,false));
        h.onActivityResult(36,Activity.RESULT_CANCELED,null);frame();
        assertTrue(find(panel(),"系统壁纸").isSelected());inPanel("取消");
        assertEquals(Appearance.SYSTEM,h.appearance.background);assertNull(h.photo);
        assertNull(WallpaperImage.decode(h,android.net.Uri.parse("file:///a.jpg")));
        assertEquals(before,h.layout.snapshot());
    }
    @Test public void lockedPageDoesNotOfferMinusOrOpenAnApplication(){
        h.layout.board.locked.add(0);h.showDesktop(0);frame();
        pressAndRelease("demo0");go("demo0");
        for(Dialog d:ShadowDialog.getShownDialogs())assertFalse(d.isShowing());
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
        assertTrue(w.pendingBoard().shelf.isEmpty());go("取消");
    }
    @Test public void folderAndDockRemoveOnlyOneEntry(){
        String saved=h.layout.snapshot();
        pressAndRelease("demo0");
        dragCell("demo0",new Point(w.getWidth()/2,w.getHeight()-h.dp(59)),0);
        go("demo0");inPanel("移出桌面");assertTrue(w.pendingBoard().dock.isEmpty());go("撤销");
        dragCell("demo1",center(get("demo0")),580);
        go("文件夹 新文件夹");go("demo1");inPanel("移出桌面");
        Board b=w.pendingBoard();assertTrue(b.shelf.contains("key1"));assertTrue(b.complete(h.apps.keySet()));
        assertFalse(b.inDock("key0").folder());go("取消");assertEquals(saved,h.layout.snapshot());
    }
    @Test public void systemPolicyStaleAndSystemPackagesAreProtected(){
        Home.App a=h.apps.get("key0");a.system=true;pressAndRelease("demo0");go("demo0");
        assertNull(find(panel(),"卸载应用"));assertNotNull(find(panel(),"应用信息"));inPanel("取消");
        a.system=false;
        UserManager manager=h.getSystemService(UserManager.class);
        Shadows.shadowOf(manager).setUserRestriction(android.os.Process.myUserHandle(),UserManager.DISALLOW_UNINSTALL_APPS,true);
        go("demo0");assertNull(find(panel(),"卸载应用"));inPanel("取消");AppActions.uninstall(h,a);
        Shadows.shadowOf(manager).clearUserRestrictions(android.os.Process.myUserHandle());
        a.target=new ComponentName(h.getPackageName(),Home.class.getName());AppActions.uninstall(h,a);
        a.target=new ComponentName("test.demo0","test.App");h.apps.remove(a.id);AppActions.uninstall(h,a);
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void uninstallAsksOnlyTheSystemAndWaitsForActualPackageChange(){
        Home.App a=h.apps.get("key0");
        org.robolectric.shadows.ShadowPackageManager pm=Shadows.shadowOf(h.getPackageManager());
        ActivityInfo target=pm.addActivityIfNotPresent(a.target);target.exported=true;pm.addOrUpdateActivity(target);
        Intent expected=new Intent(Intent.ACTION_DELETE,android.net.Uri.parse("package:test.demo0"));
        for(String name:new String[]{"third.party","trusted.installer"}){
            ActivityInfo receiver=pm.addActivityIfNotPresent(new ComponentName(name,"Installer"));
            receiver.exported=true;
            if(name.startsWith("trusted"))receiver.applicationInfo.flags|=ApplicationInfo.FLAG_SYSTEM;
            pm.addOrUpdateActivity(receiver);
            android.content.pm.ResolveInfo match=new android.content.pm.ResolveInfo();match.activityInfo=receiver;
            match.isDefault=true;pm.addResolveInfoForIntent(expected,match);
        }
        String before=h.layout.snapshot();
        pressAndRelease("demo0");go("demo0");inPanel("卸载应用");
        Intent ask=Shadows.shadowOf(h).getNextStartedActivity();
        assertNotNull(ask);assertEquals(expected.getAction(),ask.getAction());assertEquals(expected.getData(),ask.getData());
        assertEquals("trusted.installer",ask.getComponent().getPackageName());
        assertEquals(before,h.layout.snapshot());assertNotNull(w.pendingBoard().find("key0"));
        inPanel("取消");go("取消");get("demo0");
        h.apps.remove("key0");h.reconcile(h.layout);
        assertNull(h.layout.board.find("key0"));assertTrue(h.layout.board.complete(h.apps.keySet()));
    }
    @Test public void previewAndMultiSelectDoNotOfferUninstall(){
        pressAndRelease("demo1");go("整理");go("设置 demo0 首屏");
        assertNotNull(find(panel(),"卸载应用"));inPanel("取消");
        go("预览布局");go("第 1 屏");idle(190);frame();go("demo0");
        assertNull(find(panel(),"卸载应用"));assertNull(find(panel(),"应用信息"));
        inPanel("取消");go("继续调整");go("多选");go("选择 demo0");go("选择 demo1");
        go("批量设置  ·  已选 2 项");
        assertNull(find(panel(),"卸载应用"));assertNull(find(panel(),"应用信息"));
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void resolveAndroidAppRolesAndMultipleLauncherAliases()throws Exception{
        ApplicationInfo app=new ApplicationInfo();app.packageName="org.demo.app";
        app.category=ApplicationInfo.CATEGORY_UNDEFINED;
        ActivityInfo main=new ActivityInfo();main.packageName=app.packageName;main.name="Primary";main.applicationInfo=app;
        ActivityInfo second=new ActivityInfo(main);second.name="Secondary";
        ActivityInfo third=new ActivityInfo(main);third.name="Other";
        AndroidCategories system=new AndroidCategories();
        AppClassifier catalog=new AppClassifier(new org.json.JSONObject(),new org.json.JSONObject());
        system.add(main,"出行");
        assertEquals("出行",system.role(second,false));
        assertNull(system.role(second,true));
        system.add(second,"办公");
        assertNull(system.role(third,false));
        assertEquals("出行",system.classify(catalog,main,"甲",true,h.getPackageManager()).category);
        assertEquals("办公",system.classify(catalog,second,"乙",true,h.getPackageManager()).category);
        system.add(second,"社交");assertNull(system.role(second,true));
        app.flags=ApplicationInfo.FLAG_IS_GAME;
        assertEquals("游戏",AndroidCategories.declared(app));
        app.flags=0;assertNull(AndroidCategories.declared(app));
        String[] mapped={"游戏","影音","影音","摄影","社交","阅读","出行","办公","工具"};
        for(int i=0;i<mapped.length;i++){
            app.category=i;
            assertEquals(mapped[i],system.classify(catalog,third,"甲",false,h.getPackageManager()).category);
        }
        app.flags=ApplicationInfo.FLAG_SYSTEM;
        assertEquals("系统生活",system.classify(catalog,third,"相机",true,h.getPackageManager()).category);
        app.flags=ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;
        assertEquals("系统服务",system.classify(catalog,third,"短信",true,h.getPackageManager()).category);
        org.json.JSONObject preset=new org.json.JSONObject("{\"影音\":{\"packages\":[\"com.tencent.qqmusic\"]}}");
        ActivityInfo preinstall=new ActivityInfo(third);preinstall.packageName="com.tencent.qqmusic";
        assertEquals("影音",system.classify(new AppClassifier(new org.json.JSONObject(),preset),
            preinstall,"QQ音乐",false,h.getPackageManager()).category);
        app.flags=0;app.category=ApplicationInfo.CATEGORY_UNDEFINED;app.nonLocalizedLabel="未知";
        assertEquals("其他",system.classify(catalog,third,"短信",true,h.getPackageManager()).category);
    }
    @Test public void queryFunctionDeclarationsOnlyAsFallbackWithoutOpeningApplications()throws Exception{
        ApplicationInfo app=new ApplicationInfo();app.packageName="org.test.unlisted";
        app.nonLocalizedLabel="云隙";app.category=ApplicationInfo.CATEGORY_UNDEFINED;
        ActivityInfo first=new ActivityInfo();first.packageName=app.packageName;first.name="EntryOne";
        first.applicationInfo=app;first.exported=true;
        ActivityInfo second=new ActivityInfo(first);second.name="EntryTwo";
        android.content.pm.ResolveInfo match=new android.content.pm.ResolveInfo();
        match.activityInfo=first;match.isDefault=true;
        Intent camera=new Intent(android.provider.MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA);
        Shadows.shadowOf(h.getPackageManager()).addResolveInfoForIntent(camera,match);
        AndroidCategories info=new AndroidCategories();
        AppClassifier classifier=new AppClassifier(new org.json.JSONObject(),new org.json.JSONObject());
        AppClassifier.Result photo=info.classify(classifier,first,"云隙",true,h.getPackageManager());
        assertEquals("摄影",photo.category);assertEquals("系统功能",photo.source);
        assertEquals("其他",info.classify(classifier,second,"春晓",true,h.getPackageManager()).category);
        assertEquals("摄影",info.classify(classifier,second,"春晓",false,h.getPackageManager()).category);
        app.category=ApplicationInfo.CATEGORY_NEWS;
        assertEquals("阅读",info.classify(classifier,first,"云隙",false,h.getPackageManager()).category);
        app.category=ApplicationInfo.CATEGORY_UNDEFINED;
        Shadows.shadowOf(h.getPackageManager()).addResolveInfoForIntent(
                new Intent(android.provider.AlarmClock.ACTION_SET_ALARM),match);
        assertEquals("其他",new AndroidCategories().classify(classifier,first,"云隙",true,h.getPackageManager()).category);
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void pendingDoesNotIncludeHiddenOrExplicitOtherAndAllowsBatchCorrection(){
        for(String id:Arrays.asList("key0","key1","key2","key3")){
            h.apps.get(id).auto=Home.OTHER;h.apps.get(id).autoSource="未识别";
        }
        h.categories.add(Home.OTHER);h.broad.put(Home.OTHER,Home.OTHER);
        h.layout.pins.clear();h.layout.manual.put("key2",Home.OTHER);h.layout.hidden.add("key3");
        h.layout.accept(Arrangement.arrange(h.layout,h.details(),h.broad,h.capacity()));h.showDesktop(0);frame();
        String before=h.layout.snapshot();
        Point blank=new Point(w.getWidth()/2,h.dp(580));hold(blank);event(1,blank);
        go("整理");go("待分类 2");
        View content=h.findViewById(android.R.id.content);
        assertNull(find(content,"设置 demo2 "));assertNull(find(content,"设置 demo3 回收"));
        go("设置 demo0 ");assertNotNull(find(panel(),"其他 · 未识别"));inPanel("取消");
        go("多选");go("选择 demo0");go("选择 demo1");
        go("批量设置  ·  已选 2 项");inPanel("设置分类");inPanel("办公");inPanel("完成");
        get("待分类 0");get("已处理全部待分类应用");go("查看全部应用");
        assertNull(find(content,"待分类 0"));
        go("设置 demo0 ");assertNotNull(find(panel(),"办公 · 手动"));
        inPanel("设置分类");inPanel("恢复自动分类");assertNotNull(find(panel(),"其他 · 未识别"));
        inPanel("完成");get("待分类 1");
        go("精简分类");go("待分类 1");get("设置 demo0 ");assertNull(find(content,"设置 demo1 "));
        go("预览布局");go("继续调整");go("返回");go("取消");normal();
        assertEquals(before,h.layout.snapshot());assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void applyingAndReopeningPreservesManualOverride(){
        h.apps.get("key0").auto=Home.OTHER;h.apps.get("key0").autoSource="未识别";
        h.apps.get("key1").autoSource="包名预设";
        pressAndRelease("demo0");go("整理");
        go("设置 demo1 首屏");assertNotNull(find(panel(),"摄影 · 包名预设"));inPanel("取消");
        go("待分类 1");go("设置 demo0 首屏");inPanel("设置分类");inPanel("办公");inPanel("完成");
        assertFalse(h.layout.manual.containsKey("key0"));
        go("预览布局");go("应用布局");normal();
        assertEquals("办公",h.layout.manual.get("key0"));
        assertEquals("办公",h.layout.copy().detail("key0",h.details()));
        h.apps.get("key0").auto="摄影";h.apps.get("key0").autoSource="系统用途";
        h.reconcile(h.layout);pressAndRelease("demo0");go("整理");
        go("设置 demo0 首屏");assertNotNull(find(panel(),"办公 · 手动"));
        inPanel("设置分类");inPanel("恢复自动分类");assertNotNull(find(panel(),"摄影 · 系统用途"));
        inPanel("取消");go("返回");go("取消");normal();
        assertEquals("办公",h.layout.manual.get("key0"));
    }
    @Test public void appSheetAndMultipleSelectionStayInDraft(){
        h.layout.pins.clear();
        String before=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");go("设置 demo0 ");
        inPanel("首屏");assertTrue(find(panel(),"首屏").isSelected());
        inPanel("常用");assertFalse(find(panel(),"首屏").isSelected());
        inPanel("取消");get("首屏 0");get("常用 0");
        go("首屏 0");get("还没有标记首屏应用");go("查看全部应用");
        go("多选");go("选择 demo0");go("选择 demo4");
        go("批量设置  ·  已选 2 项");inPanel("常用");inPanel("完成");
        go("常用 2");get("设置 demo0 常用");get("设置 demo4 常用");
        assertNull(find(h.findViewById(android.R.id.content),"设置 demo1 "));
        go("返回");go("取消");normal();
        assertEquals(before,h.layout.snapshot());assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    private void oneScreen(){
        go("整理设置");inPanel("屏幕数量 自动紧凑");inPanel("最多 1 屏");inPanel("完成");
    }
    private void samplesWithSystem(){
        for(int i=8;i<17;i++){
            String cat=Layout.SYSTEM[i%3];
            h.apps.get("key"+i).auto=cat;h.categories.add(cat);h.broad.put(cat,cat);
        }
    }
    @Test public void oneScreenNoSystemFoldersThroughApplyAndReload()throws Exception{
        samplesWithSystem();
        String previous=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");go("左夹右三");go("整理设置");
        inPanel("首屏应用数 8 个");inPanel("12 个应用");
        inPanel("系统夹上限 0 个");inPanel("3 个");
        inPanel("系统夹上限 3 个");inPanel("0 个 · 不归集");
        inPanel("屏幕数量 自动紧凑");inPanel("最多 1 屏");inPanel("完成");
        go("预览布局");get("首屏   1 / 1");
        for(String cat:Layout.SYSTEM)assertNull(find(h.findViewById(android.R.id.content),"文件夹 "+cat));
        assertEquals(previous,h.layout.snapshot());
        go("继续调整");go("预览布局");get("首屏   1 / 1");
        go("应用布局");normal();
        Layout reloaded=new Layout();reloaded.restore(h.getSharedPreferences("desktop",0).getString("current",""));
        assertEquals(1,reloaded.board.pages.size());assertEquals(1,reloaded.target);
        assertEquals(12,reloaded.homeSize);assertEquals(0,reloaded.systemLimit);
        assertTrue(reloaded.board.complete(h.apps.keySet()));
        for(int i=8;i<17;i++)assertFalse(reloaded.board.find("key"+i).folder());
        for(int i=0;i<8;i++)assertEquals("key"+i,reloaded.board.pages.get(0).get(i).id());
        pressAndRelease("demo0");go("整理");go("整理设置");
        assertNotNull(find(panel(),"屏幕数量 最多 1 屏"));
        assertNotNull(find(panel(),"系统夹上限 0 个"));inPanel("完成");
        go("预览布局");get("首屏   1 / 1");go("继续调整");go("返回");go("取消");normal();
    }
    @Test public void impossibleFlatShowsConflictAndRequiresExplicitChange(){
        String previous=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");go("更多 ▾");inPanel("全部平铺");
        oneScreen();go("预览布局");
        assertNotNull(find(panel(),"最多 1 屏放不下"));
        assertNull(find(h.findViewById(android.R.id.content),"应用布局"));
        inPanel("返回");assertEquals(previous,h.layout.snapshot());
        go("预览布局");inPanel("改用同类放入夹并预览");
        get("首屏   1 / 1");get("同类放入夹 ▾");
        go("应用布局");normal();assertEquals(Layout.FOLDERS,h.layout.packing);
        assertEquals(1,h.layout.target);assertEquals(1,h.layout.board.pages.size());
    }
    @Test public void previewFailureDoesNotReplaceLastValidPreviewOrUndo(){
        String previous=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");oneScreen();go("预览布局");get("首屏   1 / 1");
        go("更多 ▾");inPanel("全部平铺");
        assertNotNull(find(panel(),"最多 1 屏放不下"));
        inPanel("返回");get("首屏   1 / 1");assertTrue(get("左夹右三").isSelected());
        go("更多 ▾");inPanel("全部平铺");inPanel("改为最多 2 屏并预览");
        get("首屏   1 / 2");go("撤销");get("首屏   1 / 1");
        go("重做");get("首屏   1 / 2");go("继续调整");go("返回");go("取消");normal();
        assertEquals(previous,h.layout.snapshot());
    }
    @Test public void preservePagesIgnoresLimitAndKeepsSingleScreenRuleForOtherModes(){
        h.layout.target=1;
        pressAndRelease("demo0");go("整理");go("保留页面");go("预览布局");
        get("分类桌面   2 / 2");go("继续调整");go("常用优先");
        go("预览布局");get("首屏   1 / 1");go("继续调整");go("返回");go("取消");normal();
    }
    @Test public void tooManySystemIconsSuggestsVerifiedMinimumWithoutChangingZero(){
        for(int i=0;i<h.apps.size();i++)h.apps.get("key"+i).auto=Layout.SYSTEM[0];
        h.layout.pins.clear();
        String before=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");oneScreen();go("预览布局");
        assertNotNull(find(panel(),"最多 1 屏放不下"));
        assertNotNull(find(panel(),"系统夹上限改为 1 个并预览"));
        assertNull(find(panel(),"改用精简分类并预览"));
        assertEquals(before,h.layout.snapshot());
        inPanel("调整整理设置");assertNotNull(find(panel(),"系统夹上限 0 个"));inPanel("完成");
        go("预览布局");inPanel("系统夹上限改为 1 个并预览");
        get("首屏   1 / 1");get("文件夹 系统工具");
        assertEquals(before,h.layout.snapshot());
        go("继续调整");go("返回");go("取消");normal();assertEquals(before,h.layout.snapshot());
    }
    @Test public void conflictRespectsLockedPageAndOriginalComparison(){
        h.layout.board.locked.add(1);h.showDesktop(0);frame();
        String before=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");oneScreen();go("预览布局");
        assertNotNull(find(panel(),"最多 1 屏放不下"));
        inPanel("改为最多 2 屏并预览");
        get("分类桌面 · 已锁   2 / 2");go("原图");get("原布局 · 已锁   2 / 2");
        go("返回");go("继续调整");go("返回");go("取消");normal();
        assertEquals(before,h.layout.snapshot());
    }
    @Test public void savedFirstPageAndZeroSurviveChangingKeepChoice(){
        samplesWithSystem();
        pressAndRelease("demo0");go("整理");go("整理设置");
        inPanel("首屏布局 自定义常用");inPanel("保留原布局");
        assertNull(find(panel(),"系统夹上限 0 个"));inPanel("首屏布局 保留原布局");inPanel("自定义常用");
        assertNotNull(find(panel(),"系统夹上限 0 个"));inPanel("完成");
        // Eight pins stay on page one. Four rows and nine loose system icons
        // occupy 25 positions, so automatic pagination needs two more pages.
        go("预览布局");get("分类桌面   2 / 3");
        for(String cat:Layout.SYSTEM)assertNull(find(h.findViewById(android.R.id.content),"文件夹 "+cat));
        go("第 3 屏");idle(260);frame();get("分类桌面   3 / 3");
        for(String cat:Layout.SYSTEM)assertNull(find(h.findViewById(android.R.id.content),"文件夹 "+cat));
        go("继续调整");go("返回");go("取消");normal();
    }
    @Test public void draggingCannotCreateHiddenOverflowInLimitedPreview(){
        String old=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");oneScreen();go("预览布局");get("首屏   1 / 1");
        Board overflow=h.layout.board.copy();
        assertEquals(2,overflow.pages.size());
        h.previewEdited(overflow,1);frame();get("首屏   1 / 1");
        assertEquals(old,h.layout.snapshot());go("应用布局");normal();
        assertEquals(1,h.layout.board.pages.size());
        assertTrue(h.layout.board.complete(h.apps.keySet()));
    }
    @Test public void groupedSettingsUpdateFirstScreenInPreviewOnly(){
        String before=h.layout.snapshot();
        pressAndRelease("demo0");go("整理");go("整理设置");View settings=panel();
        inPanel("首屏应用数 8 个");assertTrue(find(panel(),"8 个应用").isSelected());
        inPanel("24 个应用");
        assertNotNull(find(settings,"首屏应用数 24 个"));
        assertTrue(find(settings,"完成").performClick());frame();
        go("预览布局");go("第 1 屏");idle(260);frame();
        View content=h.findViewById(android.R.id.content);
        int visible=0;
        for(Home.App app:h.apps.values())if(find(content,app.name)!=null)visible++;
        assertEquals(24,visible);assertEquals(8,h.layout.homeSize);
        go("继续调整");go("返回");go("取消");normal();
        assertEquals(before,h.layout.snapshot());
    }
    @Test @Config(sdk=29,qualifiers="zh-rCN-w320dp-h544dp-xhdpi")
    public void shortEditorKeepsFirstRowAndSettingsReachable(){
        pressAndRelease("demo0");go("整理");
        View content=h.findViewById(android.R.id.content);
        draw(content,h.dp(320),h.dp(544));
        checkOrganizerHeader();
        View app=get("设置 demo0 首屏"),preview=get("预览布局");
        assertTrue(center(app).y+app.getHeight()/2<=center(preview).y-preview.getHeight()/2);
        assertTrue(center(get("整理设置")).x<center(get("独立页面")).x);
        go("独立页面");assertNotNull(find(panel(),"＋  添加独立页"));inPanel("完成");
        go("整理设置");assertNotNull(find(panel(),"首屏应用数 8 个"));inPanel("完成");
        go("返回");go("取消");normal();
    }
    @Test public void shelfDoesNotUninstallAndFinderOmitsHiddenItems(){
        h.layout.pins.clear();pressAndRelease("demo1");go("整理");go("设置 demo0 ");
        inPanel("移入回收区  ·  不卸载");inPanel("完成");go("预览布局");go("应用布局");
        assertTrue(h.layout.board.shelf.contains("key0"));
        assertTrue(h.apps.containsKey("key0"));
        go("搜索应用");assertNull(find(panel(),"打开 demo0"));inPanel("取消");
        Point blank=new Point(7,h.dp(390));hold(blank);event(1,blank);
        go("整理");go("回收 1");go("设置 demo0 回收");
        inPanel("移回桌面");inPanel("完成");go("预览布局");go("应用布局");
        assertTrue(h.layout.board.shelf.isEmpty());assertNotNull(h.layout.board.find("key0"));
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
    @Test public void pageLockAndPageSwapRespectCancel(){
        String before=h.layout.snapshot();
        pressAndRelease("demo1");go("页面");inPanel("锁定第 1 屏");
        assertTrue(w.pendingBoard().locked.contains(0));
        dragCell("demo1",center(get("demo3")),0);
        assertEquals("key1",w.pendingBoard().pages.get(0).get(1).id());
        go("已锁");inPanel("解锁第 1 屏");go("页面");
        inPanel("交换第 1 屏");inPanel("交换第 2 屏");
        assertEquals("key1",w.pendingBoard().pages.get(1).get(1).id());
        go("取消");normal();assertEquals(before,h.layout.snapshot());
    }
    @Test public void archiveRetentionProtectsNamedAndManualSnapshots()throws Exception{
        long manual=h.archive.save(h.layout,"",false),named=h.archive.save(h.layout,"",true);
        h.archive.rename(named,"测试存档");h.archive.setLimit(5);
        for(int i=0;i<12;i++)h.archive.save(h.layout,"",true);
        assertEquals(7,h.archive.list().size());
        assertEquals(h.layout.snapshot(),h.archive.read(manual));
        assertEquals(h.layout.snapshot(),h.archive.read(named));
        h.archive.setLimit(0);
        h.archive.save(h.layout,"",true);
        assertEquals(8,h.archive.list().size());
        h.archive.remove(Arrays.asList(named,manual));
        assertEquals(6,h.archive.list().size());
        assertTrue(h.layout.board.complete(h.apps.keySet()));
    }
    @Test public void swapFolderMemberWithOutsideShortcutByDragging(){
        h.showDesktop(1);frame();
        Board.Tile f=h.layout.board.pages.get(1).get(0);
        assertEquals(4,h.layout.board.width(f));
        String inside=f.id(),outside=f.direct.get(0);
        pressAndRelease("文件夹 "+f.name);
        Point target=center(get(h.apps.get(outside).name));go("文件夹 "+f.name);idle(250);
        dragCell(h.apps.get(inside).name,target,0);
        go("完成");
        assertEquals(inside,h.layout.board.find(outside).direct.get(0));
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        assertEquals(inside,Arrangement.arrange(h.layout,h.details(),h.broad,h.capacity()).find(outside).direct.get(0));
    }
    @Test @Config(sdk=35) public void systemBarsAndKeyboardInsets(){
        View content=h.findViewById(android.R.id.content);
        h.onWindowFocusChanged(true);
        DesktopStatus bar=desktopBar();
        content.dispatchApplyWindowInsets(new WindowInsets.Builder().setVisible(WindowInsets.Type.statusBars(),true)
            .setInsets(WindowInsets.Type.statusBars(),Insets.of(0,101,0,0)).build());
        assertEquals(View.INVISIBLE,bar.getVisibility());
        content.dispatchApplyWindowInsets(new WindowInsets.Builder().setVisible(WindowInsets.Type.statusBars(),false)
            .setInsetsIgnoringVisibility(WindowInsets.Type.statusBars(),Insets.of(0,101,0,0)).build());
        assertEquals(101,content.getPaddingTop());assertEquals(View.VISIBLE,bar.getVisibility());
        h.appearance.customBar=false;h.chrome(false);
        assertEquals(View.GONE,bar.getVisibility());
        WindowInsets hidden=new WindowInsets.Builder().setInsets(WindowInsets.Type.statusBars(),Insets.of(0,66,0,0))
            .setVisible(WindowInsets.Type.navigationBars(),false).build();
        content.dispatchApplyWindowInsets(hidden);
        assertEquals(66,content.getPaddingTop());assertEquals(0,content.getPaddingBottom());
        WindowInsets input=new WindowInsets.Builder().setInsets(WindowInsets.Type.systemBars(),Insets.of(0,66,0,45))
            .setInsets(WindowInsets.Type.displayCutout(),Insets.of(0,85,0,0)).build();
        content.dispatchApplyWindowInsets(input);
        assertEquals(85,content.getPaddingTop());assertEquals(45,content.getPaddingBottom());
        content.dispatchApplyWindowInsets(new WindowInsets.Builder(input).setInsets(WindowInsets.Type.ime(),Insets.of(0,0,0,660)).build());
        assertEquals(660,content.getPaddingBottom());
        content.dispatchApplyWindowInsets(input);assertEquals(45,content.getPaddingBottom());
    }
    @Test public void previewComparisonCannotChangeOrLaunch(){
        String original=h.layout.snapshot();pressAndRelease("demo0");go("整理");go("预览布局");
        go("双类并排");assertTrue(get("撤销").isEnabled());go("撤销");assertTrue(get("重做").isEnabled());go("重做");
        go("原图");assertFalse(get("应用布局").isEnabled());assertFalse(get("撤销").isEnabled());
        go("第 1 屏");go("demo0");
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
        go("返回");go("继续调整");go("预览布局");
        assertTrue(get("撤销").isEnabled());assertTrue(get("双类并排").isSelected());
        go("继续调整");go("返回");go("取消");normal();
        assertEquals(original,h.layout.snapshot());
    }
    @Test public void previewSettingsAndApply(){
        h.layout.pins.clear();
        Point blank=new Point(w.getWidth()/2,h.dp(580));
        hold(blank);event(1,blank);
        go("整理");
        View cell=get("设置 demo0 ");
        cell.performClick();frame();
        Dialog popup=ShadowDialog.getLatestDialog();
        assertTrue(popup.isShowing());
        View v=popup.getWindow().getDecorView();find(v,"首屏").performClick();
        find(v,"完成").performClick();frame();
        assertFalse(h.layout.pins.contains("key0"));
        go("预览布局");
        assertNotNull(get("分类桌面   2 / 2"));
        go("双类并排");go("应用布局");
        assertEquals(Layout.PAIRS,h.layout.packing);assertTrue(h.layout.pins.contains("key0"));
        assertEquals("key0",first().get(0).id());
        assertTrue(h.layout.board.complete(h.apps.keySet()));
        List<Board.Tile> row=h.layout.board.pages.get(1);
        assertTrue(row.get(0).folder()&&!row.get(1).folder()&&row.get(2).folder()&&!row.get(3).folder());
        assertNull(Shadows.shadowOf(h).getNextStartedActivity());
    }
}
