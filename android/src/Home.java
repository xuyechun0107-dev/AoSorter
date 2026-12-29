package com.aosorter.home;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.*;
import android.text.*;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.text.Collator;
import java.util.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public class Home extends Activity {
    static final int INK=0xff18181c, BLUE=0xff0066d7, MUTED=0xff68686e, LIGHT=0xffe6f1ff, WHITE=0xffffffff;
    static final int GROUPED=0xfff2f2f7;
    static final String OTHER=AppClassifier.OTHER;
    static class App {
        String id,name,auto;
        String autoSource="自动";
        ComponentName target;
        Drawable icon;
        Palette.Tone tone=Palette.UNKNOWN;
        boolean needsPlate,system;
        Drawable image(){
            Drawable.ConstantState cs=icon.getConstantState();
            return cs==null?icon:cs.newDrawable().mutate();
        }
    }
    final LinkedHashMap<String,App> apps=new LinkedHashMap<>();
    final Set<String> categories=new LinkedHashSet<>();
    private AppClassifier classifier;
    private AndroidCategories androidCategories;
    final Map<String,String> broad=new LinkedHashMap<>();
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private SharedPreferences prefs;
    private SharedPreferences counts;
    private DesktopWallpaper wallpaper;
    private AppearancePanel appearancePanel;
    private boolean lightChrome,started;
    private boolean revealed;
    private boolean waitingForStatus;
    private DesktopStatus status;
    private final Runnable openCombinedPanel=this::finishPanelPull;
    private final Runnable hideControls=()->{
        if(started&&!isDestroyed()&&hasWindowFocus()&&customStatus())applyNavigation(getWindow());
    };
    Appearance appearance;
    Bitmap photo;
    private AppearancePanel imageRequest;
    Archive archive;
    private final Map<String,IconAnalysis.Appearance> tones=new HashMap<>();
    Layout layout=new Layout();
    private Planner planner;
    private Workspace workspace;
    private boolean loading=true;
    private int revision;
    private BroadcastReceiver updates;
    private SoftwareUpdates releases;
    private HomeSetup setup;
    private final Set<Dialog> panels=new LinkedHashSet<>();
    AlertDialog.Builder alert(){
        return new AlertDialog.Builder(this){
            @Override public AlertDialog show(){return track(super.show());}
        };
    }
    <T extends Dialog> T track(T dialog){return track(dialog,null);}
    <T extends Dialog> T track(T dialog,Runnable dismissed){
        panels.add(dialog);
        // A focused sheet has its own window and would otherwise bring the three keys back.
        if(dialog.isShowing())applyNavigation(dialog.getWindow());
        else dialog.setOnShowListener(d->applyNavigation(dialog.getWindow()));
        dialog.setOnDismissListener(d->{panels.remove(dialog);if(dismissed!=null)dismissed.run();});return dialog;
    }
    private void closePanels(){
        for(Dialog panel:new ArrayList<>(panels))if(panel.isShowing())panel.dismiss();
        panels.clear();
    }

    int capacity(){return Layout.PAGE_SIZE;}
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    LinearLayout row(boolean vertical){
        LinearLayout r=new LinearLayout(this);
        r.setOrientation(vertical?LinearLayout.VERTICAL:LinearLayout.HORIZONTAL);
        r.setGravity(vertical?Gravity.CENTER_HORIZONTAL:Gravity.CENTER_VERTICAL);
        return r;
    }
    LinearLayout.LayoutParams fill(int h){return new LinearLayout.LayoutParams(-1,h);}
    LinearLayout.LayoutParams share(int h){return new LinearLayout.LayoutParams(0,h,1);}
    GradientDrawable box(int color,int radius){
        GradientDrawable bg=new GradientDrawable();bg.setColor(color);bg.setCornerRadius(dp(radius));return bg;
    }
    TextView label(String text,int size,int color,boolean bold){
        TextView v=new TextView(this);v.setText(text);v.setTextSize(size);v.setTextColor(color);
        if(bold)v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setGravity(Gravity.CENTER_VERTICAL);v.setSingleLine();v.setEllipsize(TextUtils.TruncateAt.END);
        return v;
    }
    TextView button(String text,boolean primary,Runnable task){
        TextView v=label(text,14,primary?WHITE:BLUE,true);
        v.setGravity(Gravity.CENTER);v.setPadding(dp(12),0,dp(12),0);
        v.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x182b72d8),box(primary?BLUE:WHITE,14),null));
        v.setOnClickListener(x->task.run());v.setFocusable(true);
        return v;
    }
    void space(LinearLayout r,int size){r.addView(new Space(this),dp(size),dp(size));}
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        prefs=getSharedPreferences("desktop",MODE_PRIVATE);
        appearance=new Appearance(prefs);
        counts=getSharedPreferences("launches",MODE_PRIVATE);
        archive=new Archive(this);
        releases=new SoftwareUpdates(this);
        setup=new HomeSetup(this);
        try{layout.restore(prefs.getString("current","{}"));}
        catch(JSONException|IllegalArgumentException badData){layout=new Layout();toast("无法读取已有布局，已临时使用自动排列");}
        if(Build.VERSION.SDK_INT>=28){
            WindowManager.LayoutParams params=getWindow().getAttributes();
            params.layoutInDisplayCutoutMode=WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(params);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        if(Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);
        status=new DesktopStatus(this);
        wallpaper=new DesktopWallpaper(this);
        wallpaper.show(appearance,null);
        workspace=new Workspace(this,false);
        showDesktop(0);
        ViewGroup decor=(ViewGroup)getWindow().getDecorView();
        decor.addView(status,new FrameLayout.LayoutParams(-1,dp(38),Gravity.TOP));
        if(Build.VERSION.SDK_INT<30)decor.setOnSystemUiVisibilityChangeListener(flags->{
            if(!customStatus())return;
            boolean visible=(flags&View.SYSTEM_UI_FLAG_FULLSCREEN)==0;
            showSystemIndicators(visible);
            if(visible&&waitingForStatus)finishPanelPull();
        });
        View content=findViewById(android.R.id.content);
        content.setOnApplyWindowInsetsListener(this::applyInsets);
        content.requestApplyInsets();
        if(appearance.background==Appearance.PHOTO){
            Appearance initial=appearance;
            worker.execute(()->{
                Bitmap saved=WallpaperImage.load(this);
                runOnUiThread(()->{
                    if(isDestroyed()||photo!=null||initial!=appearance)return;
                    photo=saved;
                    if(photo==null){
                        appearance.background=Appearance.SYSTEM;appearance.frost=false;appearance.dim=0;
                        toast("无法读取照片，已临时使用系统壁纸");
                    }
                    if(appearancePanel==null)wallpaper.show(appearance,photo);
                });
            });
        }
        updates=new BroadcastReceiver(){
            public void onReceive(Context context,Intent event){
                if(Intent.ACTION_PACKAGE_REMOVED.equals(event.getAction())&&event.getBooleanExtra(Intent.EXTRA_REPLACING,false))return;
                refreshInventory();
            }
        };
        IntentFilter f=new IntentFilter();
        f.addAction(Intent.ACTION_PACKAGE_ADDED);f.addAction(Intent.ACTION_PACKAGE_CHANGED);
        f.addAction(Intent.ACTION_PACKAGE_REMOVED);f.addDataScheme("package");
        if(Build.VERSION.SDK_INT>=33)registerReceiver(updates,f,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(updates,f);
    }
    @Override protected void onStart(){super.onStart();started=true;status.monitor(customStatus());wallpaper.watch(true);}
    @Override public void onResume(){super.onResume();status.update();refresh();setup.resume();releases.resume();}
    @Override protected void onStop(){
        started=false;cancelPanelPull();status.removeCallbacks(hideControls);
        status.monitor(false);wallpaper.watch(false);super.onStop();
    }
    @Override public void onWindowFocusChanged(boolean focused){
        super.onWindowFocusChanged(focused);
        cancelPanelPull();
        status.removeCallbacks(hideControls);
        if(focused){applyNavigation(getWindow());setup.ready();}
    }
    @Override public void onPause(){setup.pause();releases.pause();cancelPanelPull();workspace.cancelTouch();super.onPause();}
    @Override public void onDestroy(){
        status.monitor(false);imageRequest=null;setup.pause();releases.close();
        closePanels();
        revision++;worker.shutdownNow();if(updates!=null)unregisterReceiver(updates);
        if(archive!=null)archive.close();super.onDestroy();
    }
    @Override protected void onNewIntent(Intent i){
        super.onNewIntent(i);setIntent(i);
        hideHints();
        closePanels();
        if(planner!=null)planner.dismissSheet();
        showDesktop(0);
    }
    void appearanceSettings(){
        if(appearancePanel!=null)return;
        Appearance draft=new Appearance(prefs);
        draft.background=appearance.background;
        draft.frost=appearance.frost;draft.dim=appearance.dim;
        appearancePanel=new AppearancePanel(this,draft);
        appearancePanel.open();
    }
    boolean canBlurSystem(){return wallpaper.canBlurSystem();}
    void wallpaperCapabilityChanged(){
        if(appearancePanel!=null&&appearancePanel.showing())appearancePanel.refreshEffect();
    }
    void previewWallpaper(AppearancePanel owner,Appearance draft,Bitmap image,boolean onlyTint){
        if(owner!=appearancePanel)return;
        if(onlyTint)wallpaper.update();
        else{
            wallpaper.backdrop(false,false);
            wallpaper.show(draft,image);
        }
    }
    void endAppearancePreview(AppearancePanel owner){
        if(appearancePanel!=owner)return;
        appearancePanel=null;
        if(imageRequest==owner)imageRequest=null;
        if(isDestroyed())return;
        wallpaper.show(appearance,photo);backdrop(false);
    }
    void choosePhoto(AppearancePanel requester){
        Intent picker=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("image/*").putExtra(Intent.EXTRA_LOCAL_ONLY,true);
        try{imageRequest=requester;startActivityForResult(picker,36);}
        catch(ActivityNotFoundException|SecurityException e){imageRequest=null;toast("未找到可用的系统照片选择器");}
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=36)return;
        AppearancePanel owner=imageRequest;imageRequest=null;
        if(owner==null||!owner.showing()||result!=RESULT_OK||data==null||data.getData()==null)return;
        owner.busy(true);
        worker.execute(()->{
            Bitmap selected=WallpaperImage.decode(this,data.getData());
            runOnUiThread(()->{
                if(isDestroyed()||!owner.showing())return;
                owner.busy(false);
                if(selected!=null)owner.selected(selected);
                else toast("无法读取照片，请换一张较小的本地图片");
            });
        });
    }
    void saveAppearance(AppearancePanel panel,Appearance next,Bitmap choice){
        if(next.background!=Appearance.PHOTO||choice==photo){
            applyAppearance(panel,next,choice);return;
        }
        panel.busy(true);
        worker.execute(()->{
            File staged=WallpaperImage.stage(this,choice);
            runOnUiThread(()->{
                if(isDestroyed()||!panel.showing()){if(staged!=null)staged.delete();return;}
                panel.busy(false);
                if(WallpaperImage.install(this,staged))applyAppearance(panel,next,choice);
                else{
                    if(staged!=null)staged.delete();
                    toast("没有保存照片，请检查可用空间");
                }
            });
        });
    }
    private void applyAppearance(AppearancePanel panel,Appearance next,Bitmap choice){
        if(appearancePanel!=panel)return;
        appearance=next;
        photo=next.background==Appearance.PHOTO?choice:null;
        next.save(prefs);panel.close();
        chrome(lightChrome);workspace.restyle();
        if(photo==null)WallpaperImage.clear(this);
    }
    void backdrop(boolean folder){
        if(appearancePanel==null)wallpaper.backdrop(lightChrome,folder);
    }
    boolean customStatus(){return !lightChrome&&appearance.customBar;}
    private boolean canPullPanel(){
        return started&&customStatus()&&hasWindowFocus()&&panels.isEmpty();
    }
    void expandSystemPanel(boolean quick){
        if(!canPullPanel()||waitingForStatus)return;
        if(DesktopStatus.unifiedPanel()){
            // Smartisan treats an edge swipe in fullscreen as a transient bar.
            // Let the system own the clock BEFORE expanding its combined panel,
            // otherwise that timer can close the panel or linger over Home.
            // Preserve layout and navigation flags. Focus return restores fullscreen.
            waitingForStatus=true;
            View decor=getWindow().getDecorView();
            decor.setSystemUiVisibility(decor.getSystemUiVisibility()&~View.SYSTEM_UI_FLAG_FULLSCREEN);
            // Some builds omit the visibility callback for an already visible bar.
            status.postDelayed(openCombinedPanel,120);
            return;
        }
        if(quick&&tryPanel("expandSettingsPanel"))return;
        if(!tryPanel("expandNotificationsPanel"))
            toast("此设备限制直接下拉，可在「桌面外观」选择「系统原生」");
    }
    private void cancelPanelPull(){
        waitingForStatus=false;status.removeCallbacks(openCombinedPanel);
    }
    private void finishPanelPull(){
        if(!waitingForStatus)return;
        cancelPanelPull();
        if(!canPullPanel())return;
        if(!tryPanel("expandNotificationsPanel")){
            applyNavigation(getWindow());
            toast("此设备限制直接下拉，可在「桌面外观」选择「系统原生」");
            return;
        }
        // A successful request can still be ignored. Losing focus to the
        // panel cancels this fallback; it never shortens an open panel.
        status.removeCallbacks(hideControls);
        status.postDelayed(hideControls,600);
    }
    boolean tryPanel(String method){
        // EXPAND_STATUS_BAR allows an expansion request, never notification access.
        // The SDK does not expose these methods on every ROM. Leave native edge
        // gestures available when the system does not provide them to a launcher.
        try{
            Object service=getSystemService(Context.STATUS_BAR_SERVICE);
            if(service==null)return false;
            service.getClass().getMethod(method).invoke(service);
            return true;
        }catch(ReflectiveOperationException|RuntimeException|LinkageError unavailable){return false;}
    }
    private void showSystemIndicators(boolean visible){
        boolean wasRevealed=revealed;
        revealed=customStatus()&&visible;
        status.setVisibility(!customStatus()?View.GONE:revealed?View.INVISIBLE:View.VISIBLE);
        // A manual edge reveal still needs time to use the navigation keys.
        // Repeated insets during one reveal must not restart its timeout.
        if(!revealed)status.removeCallbacks(hideControls);
        else if(started&&!wasRevealed)status.postDelayed(hideControls,3000);
    }
    private WindowInsets applyInsets(View v,WindowInsets in){
        int left=0,right=0,bottom=0,top;
        boolean covered=revealed;
        if(Build.VERSION.SDK_INT>=30){
            Insets safe=in.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            left=safe.left;right=safe.right;bottom=safe.bottom;top=safe.top;
            if(customStatus()){
                top=Math.max(top,in.getInsetsIgnoringVisibility(WindowInsets.Type.statusBars()).top);
                covered=in.isVisible(WindowInsets.Type.statusBars());
                if(covered)bottom=in.getInsets(WindowInsets.Type.displayCutout()|WindowInsets.Type.ime()).bottom;
            }
        }else if(lightChrome){
            // The legacy adjustResize decor owns the editor's status and keyboard insets.
            top=0;
        }else{
            top=Math.max(in.getStableInsetTop(),in.getSystemWindowInsetTop());
            if(Build.VERSION.SDK_INT>=28&&in.getDisplayCutout()!=null){
                DisplayCutout cut=in.getDisplayCutout();
                left=cut.getSafeInsetLeft();right=cut.getSafeInsetRight();
                top=Math.max(top,cut.getSafeInsetTop());bottom=cut.getSafeInsetBottom();
            }
        }
        if(customStatus())top=Math.max(dp(38),top);
        if(status.getLayoutParams()!=null&&status.getLayoutParams().height!=top){
            status.getLayoutParams().height=top;status.requestLayout();
        }
        status.insets(in,top);
        showSystemIndicators(covered);
        v.setPadding(left,top,right,bottom);
        return in;
    }
    void chrome(boolean light){
        cancelPanelPull();lightChrome=light;backdrop(false);
        if(light&&Build.VERSION.SDK_INT<30)findViewById(android.R.id.content).setPadding(0,0,0,0);
        status.monitor(started&&customStatus());
        showSystemIndicators(false);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN|
            (light?WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE:WindowManager.LayoutParams.SOFT_INPUT_ADJUST_NOTHING));
        applyNavigation(getWindow());
        getWindow().setStatusBarColor(light?GROUPED:Color.TRANSPARENT);
        getWindow().setNavigationBarColor(light?GROUPED:Color.TRANSPARENT);
        getWindow().getDecorView().requestApplyInsets();
    }
    void applyNavigation(Window window){
        // Only this window goes immersive. A swipe from the edge can reveal system controls.
        if(window==null)return;
        // A dialog can inherit windowShowWallpaper from HomeTheme. Only the full-screen
        // activity should own the wallpaper, including during the live appearance preview.
        if(window!=getWindow())window.clearFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        if(Build.VERSION.SDK_INT>=30){
            // Chrome also runs on cold start, before setContentView attaches the window.
            WindowInsetsController bars=window.getDecorView().getWindowInsetsController();
            if(bars==null)return;
            int appearance=WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            bars.setSystemBarsAppearance(lightChrome?appearance:0,appearance);
            // Transient overlays do not report visibility. Use an observable reveal on
            // the custom desktop so the system clock never covers the local one.
            bars.setSystemBarsBehavior(customStatus()&&window==getWindow()?WindowInsetsController.BEHAVIOR_SHOW_BARS_BY_SWIPE:
                WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            if(customStatus())bars.hide(WindowInsets.Type.navigationBars()|WindowInsets.Type.statusBars());
            else{bars.show(WindowInsets.Type.statusBars());bars.hide(WindowInsets.Type.navigationBars());}
        }else{
            int flags=View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|
                (customStatus()&&window==getWindow()?View.SYSTEM_UI_FLAG_IMMERSIVE:View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
            if(window==getWindow()&&!lightChrome){
                flags|=View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|View.SYSTEM_UI_FLAG_LAYOUT_STABLE|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION;
            }
            if(customStatus())flags|=View.SYSTEM_UI_FLAG_FULLSCREEN;
            if(lightChrome)flags|=View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            window.getDecorView().setSystemUiVisibility(flags);
        }
    }
    void showDesktop(int page){
        if(getCurrentFocus()!=null)hideKeyboard(getCurrentFocus());
        planner=null;chrome(false);
        if(workspace.getParent()==null)setContentView(workspace);
        // A saved board can mention removed apps. Resolve the installed components
        // before any icon is rendered, including cold starts after a package update.
        workspace.show(loading||apps.isEmpty()?null:layout.board,page);
    }
    void organize(){
        if(loading||planner!=null||!workspace.editing())return;
        releases.dismissHint();
        Layout pending=layout.copy();Board edited=workspace.pendingBoard();
        pending.keepFolderEdits(layout.board,edited);pending.accept(edited);pending.syncRules();
        chrome(true);planner=new Planner(this,pending);setContentView(planner);
    }
    void resumeEdit(){
        planner=null;chrome(false);
        setContentView(workspace);workspace.returnToEdit();
    }
    void hideKeyboard(View v){
        ((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(v.getWindowToken(),0);
    }
    void inspect(App app){if(planner!=null)planner.inspect(app);}
    void folderRule(Board.Tile tile){if(planner!=null)planner.folderRule(tile);}
    void previewEdited(Board board,int page){if(planner!=null)planner.previewEdited(board,page);}
    void previewCompare(){if(planner!=null)planner.compare();}
    void previewPages(){if(planner!=null)planner.pages();}
    Arrangement.Data planningData(){
        Arrangement.Data result=new Arrangement.Data();
        for(App app:apps.values()){
            result.names.put(app.id,app.name);
            result.colors.put(app.id,app.tone);
            int n=counts.getInt(app.id,0);
            if(n>0)result.launches.put(app.id,n);
        }
        return result;
    }
    @Override public void onBackPressed(){
        if(planner!=null)planner.back();
        else if(!workspace.back()&&!isDefault())finish();
    }
    String helpTitle(){
        String title="AoSorter 桌面";
        try{
            String version=getPackageManager().getPackageInfo(getPackageName(),0).versionName;
            if(!TextUtils.isEmpty(version))return title+" "+version;
        }catch(PackageManager.NameNotFoundException ignored){}
        return title;
    }
    boolean idleForHint(){
        return !loading&&planner==null&&workspace.idleDesktop()&&panels.isEmpty()&&hasWindowFocus()&&!releases.showingHint();
    }
    boolean setupVisible(){return setup.visible();}
    void hideHints(){setup.dismiss();releases.dismissHint();}
    void settings(){
        String[] items={"布局备份与恢复","撤销上次整理","重做上次整理","刷新应用列表","选择默认桌面","桌面运行设置","使用说明",releases.label()};
        Panels.choose(this,isDefault()?"AoSorter · 默认桌面":"AoSorter · 预览模式",items,-1,n->{
                if(n==0)new BackupPanel(this).open();
                if(n==1||n==2)confirmHistory(n==1);
                if(n==3)refreshInventory();
                if(n==4)setup.chooseHome();
                if(n==5)setup.open();
                if(n==7)releases.open();
                if(n==6)alert().setTitle(helpTitle()).setIcon(getApplicationInfo().icon)
                    .setMessage("每屏 6 行 4 列，底栏独立。从屏幕底边向上滑可临时调出系统导航键。\n\n"
                        +"清理后台后回到原厂桌面时，可在「整理」右上角菜单打开「桌面运行设置」，检查默认桌面并查看本机的自启动或后台设置。\n\n"
                        +"长按空白处或图标进入编辑。点「外观」，也可以进入「整理」，点「多选」左侧的「桌面外观」。选择「系统壁纸」「清晰」并把调暗设为 0%，即可显示手机主屏壁纸。底栏、文件夹和状态栏可单独调整。\n\n"
                        +"iPhone 风格下，"+DesktopStatus.pullHint()+"若设备限制直接下拉，请将状态栏改为「系统原生」。从桌面中间下滑仍是搜索。\n\n"
                        +"轻点带减号的应用可移入回收区或申请卸载。移出桌面可撤销，系统确认卸载后无法用布局备份恢复应用。\n\n"
                        +"拖到边缘可翻页，叠在图标上稍停可建夹。点「页面」可锁定或交换页面。\n\n"
                        +"整理模式决定预览时如何排列。设置页的应用列表仍按分类显示。\n\n"
                        +"「系统夹上限」约束所有页面的新系统夹，设为 0 不再生成系统夹。锁定和保留的页面不变。\n\n"
                        +"「最多几屏」包括独立页和锁定页。先保留首屏标记，再调整自动填入的应用和文件夹。若仍放不下，会提示调整设置。保留页面模式始终沿用原有屏数。\n\n"
                        +"分区整理优先让同类应用成组，减少拆散分类。\n\n"
                        +"常用优先会让从本桌面打开次数多的应用优先填入首屏空位。未积累使用记录时，前两种预览可能相同。\n\n"
                        +"保留页面不跨屏移动应用，保留首屏、锁定页和文件夹，只在其余各屏内按分类排列散放图标。\n\n"
                        +"色彩渐变按图标主色排列，可选起始颜色、平铺或同色入夹。\n\n"
                        +"轻点应用设置位置和分类。标「首屏」可固定在第一屏。标「常用」会优先放在分类文件夹旁，两个分类整理模式都使用这些标记。点「待分类」可处理未识别的应用。手动选择优先，回收区只隐藏图标。\n\n"
                        +"预览可对照原图、调整页面、拖动分组或在文件夹内更换直达应用。点「应用布局」才会替换桌面。更改前自动备份，可在本菜单恢复。")
                    .setPositiveButton("知道了",null).show();
            });
    }
    Map<String,String> details(){
        Map<String,String> result=new LinkedHashMap<>();
        for(App app:apps.values())result.put(app.id,app.auto);
        return result;
    }
    private JSONObject asset(String file){
        try(BufferedReader reader=new BufferedReader(new InputStreamReader(getAssets().open(file),"UTF-8"))){
            StringBuilder data=new StringBuilder();String line;
            while((line=reader.readLine())!=null)data.append(line).append('\n');
            return new JSONObject(data.toString());
        }catch(IOException|JSONException invalid){
            // A missing optional dictionary must not block the user's entire desktop.
            android.util.Log.w("AoSorter","无法加载分类文件 "+file);
            return new JSONObject();
        }
    }
    private void loadRules(){
        if(classifier!=null)return;
        JSONObject mappings=asset("compact.json"),rules=asset("rules.json");
        for(Iterator<String> it=rules.keys();it.hasNext();)categories.add(it.next());
        for(Iterator<String> it=mappings.keys();it.hasNext();){
            String key=it.next();broad.put(key,mappings.optString(key,key));categories.add(key);
        }
        classifier=new AppClassifier(rules,asset("catalog.json"));
    }
    private void refreshInventory(){
        worker.execute(()->{tones.clear();androidCategories=null;});
        refresh();
    }
    void refresh(){
        int generation=++revision;
        worker.execute(()->{
            try{
                loadRules();
                PackageManager pm=getPackageManager();
                Intent query=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
                if(androidCategories==null)androidCategories=AndroidCategories.read(pm);
                List<App> results=new ArrayList<>();
                List<ResolveInfo> launchers=pm.queryIntentActivities(query,0);
                Set<String> seen=new HashSet<>(),multiple=new HashSet<>();
                for(ResolveInfo entry:launchers){
                    ActivityInfo info=entry.activityInfo;
                    if(info!=null&&info.exported&&!seen.add(info.packageName))multiple.add(info.packageName);
                }
                for(ResolveInfo entry:launchers){
                    ActivityInfo info=entry.activityInfo;
                    if(info==null||!info.exported||info.applicationInfo==null||getPackageName().equals(info.packageName))continue;
                    App app=new App();app.target=new ComponentName(info.packageName,info.name);
                    app.system=AppActions.system(info.applicationInfo);
                    app.id=app.target.flattenToString();
                    app.name=entry.loadLabel(pm).toString();
                    app.icon=entry.loadIcon(pm);
                    if(app.icon==null)app.icon=pm.getDefaultActivityIcon();
                    else {
                        IconAnalysis.Appearance look=tones.computeIfAbsent(app.id,key->IconAnalysis.sample(app.image()));
                        app.tone=look.tone;app.needsPlate=look.plate;
                    }
                    AppClassifier.Result match=androidCategories.classify(classifier,info,app.name,multiple.contains(info.packageName),pm);
                    app.auto=match.category;app.autoSource=match.source;
                    results.add(app);
                }
                Collator c=Collator.getInstance(Locale.CHINA);
                Collections.sort(results,(x,y)->c.compare(x.name,y.name));
                runOnUiThread(()->{
                    if(generation!=revision||isDestroyed())return;

                    if(results.isEmpty()){
                        loading=false;toast("暂无可读取的应用，请稍后刷新");return;
                    }
                    Map<String,App> all=new LinkedHashMap<>();
                    for(App app:results)all.put(app.id,app);
                    boolean changed=!apps.keySet().equals(all.keySet());
                    if(changed){
                        closePanels();
                        workspace.cancelTouch();
                    }
                    apps.clear();apps.putAll(all);
                    loading=false;
                    boolean first=layout.board==null&&!prefs.contains("current");
                    if(first&&layout.favorites.isEmpty())
                        layout.favorites.addAll(systemDock());
                    reconcile(layout);
                    if(first&&layout.board.complete(apps.keySet()))prefs.edit().putString("current",layout.snapshot()).apply();
                    if(changed&&workspace.editing())workspace.alignInventory();
                    if(planner!=null)planner.refresh(changed);
                    else workspace.refresh(layout.board,changed);
                    setup.ready();
                });
            }catch(Exception error){runOnUiThread(()->{
                if(generation==revision){loading=false;toast("未能读取应用，请重新打开桌面");}
            });}
        });
    }
    void reconcile(Layout model){
        model.retain(apps.keySet());
        Board b=model.board==null?Arrangement.plan(model,details(),broad,capacity(),planningData()).board:model.board.reconcile(apps.keySet(),capacity());
        model.recoverGroups(b,details(),broad);
        model.accept(b);
    }
    List<String> systemDock(){
        List<String> ids=new ArrayList<>();
        // Prefer ordinary system launch targets. Never fill a gap with a debug activity.
        String[][] roles={{"电话","拨号",".dialer",".phone"},{"信息","短信",".messaging",".mms"},
            {"浏览器",".browser","chrome"},{"相机",".camera"},{"联系人","通讯录",".contacts"},
            {"图库","相册",".gallery","photos"},{"文件",".documentsui"},{"设置",".settings"}};
        for(String[] aliases:roles){
            for(App app:apps.values()){
                if(!app.auto.startsWith("系统")||ids.contains(app.id))continue;
                String name=(app.name+" "+app.target.getPackageName()).toLowerCase(Locale.ROOT);
                if(name.contains("webview")||name.contains("tester"))continue;
                if(Arrays.stream(aliases).anyMatch(name::contains)){ids.add(app.id);break;}
            }
            if(ids.size()==Layout.LIMIT)break;
        }
        return ids;
    }
    boolean save(Layout proposal,int page){
        if(proposal.board==null||!proposal.board.complete(apps.keySet())){
            toast("应用清单有变化，请重新预览");return false;
        }
        String old=layout.snapshot(),next=proposal.snapshot();
        if(!next.equals(old)){
            try{archive.save(layout,"",true);}
            catch(RuntimeException e){toast("自动备份失败，未更改桌面。请检查可用空间");return false;}
            prefs.edit().putString("undo",old).remove("redo").putString("current",next).apply();
        }
        layout=proposal;
        showDesktop(page);
        return true;
    }
    private void confirmHistory(boolean undo){
        String key=undo?"undo":"redo",action=undo?"撤销":"重做";
        String previous=prefs.getString(key,null);
        if(previous==null){toast("暂无可"+action+"的操作");return;}
        alert().setTitle(action+"上次整理？")
                .setMessage("恢复布局和标记，当前未应用的调整将放弃。")
                .setNegativeButton("取消",null).setPositiveButton(action,(d,w)->{
                    try{
                        Layout before=new Layout();before.restore(previous);reconcile(before);
                        if(!before.board.complete(apps.keySet()))throw new IllegalArgumentException();
                        archive.save(layout,"",true);
                        prefs.edit().remove(key).putString(undo?"redo":"undo",layout.snapshot()).putString("current",before.snapshot()).apply();
                        layout=before;showDesktop(0);toast("已"+action);
                    }catch(JSONException|RuntimeException e){toast("无法恢复上次布局");}
                }).show();
    }
    boolean isDefault(){
        ResolveInfo h=getPackageManager().resolveActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME),PackageManager.MATCH_DEFAULT_ONLY);
        return h!=null && h.activityInfo!=null && getPackageName().equals(h.activityInfo.packageName);
    }
    void launch(App app){
        if(planner!=null||workspace.editing())return;
        try{
            startActivity(Intent.makeMainActivity(app.target).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED));
            counts.edit().putInt(app.id,Math.min(1000000000,counts.getInt(app.id,0)+1)).apply();
        }
        catch(RuntimeException e){toast("暂时无法打开这个应用");refresh();}
    }
    ImageView icon(App app){
        return Glass.icon(this,app);
    }
}
