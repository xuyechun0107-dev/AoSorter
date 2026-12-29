package com.aosorter.home;

import android.graphics.*;
import android.text.InputFilter;
import android.view.*;
import android.view.animation.*;
import android.widget.*;
import com.aosorter.home.Board.Source;
import com.aosorter.home.Board.Tile;
import java.util.*;

/** A four-column home screen. Editing works on a private copy until Done. */
final class Workspace extends FrameLayout {
    private final Home h;
    private final boolean preview;
    private final LinearLayout root,header,indicator,dock;
    private final FrameLayout viewport;
    private Glass dockGlass;
    private int cellSize,folderSize,captionHeight,gridWidth,gridHeight;
    private boolean showingDots;
    private final Runnable restSearch=this::restoreSearch;
    private final int slop;
    private final List<Slot> slots=new ArrayList<>();
    private Board board;
    private int page,folderPage,previewLimit;
    private Tile folder;
    private android.graphics.drawable.Drawable softDesktop;
    private boolean editing,original;
    private final Deque<Board> undo=new ArrayDeque<>(),redo=new ArrayDeque<>();
    private LinearLayout grid;
    private View neighbor;
    private int neighborDirection;
    private static final int FOLDER_SIZE=9;
    private static final int DESKTOP=0, INSIDE=1, DOCK=2;
    private static final class Slot {
        final int area,index;
        final View view;
        final Source source;
        Slot(int area,int index,View v,Source s){this.area=area;this.index=index;view=v;source=s;}
    }
    private int d(int n){return h.dp(n);}
    private final int[] origin=new int[2],location=new int[2];
    private Rect rect(View v){
        getLocationOnScreen(origin);v.getLocationOnScreen(location);
        int x=location[0]-origin[0],y=location[1]-origin[1];
        return new Rect(x,y,x+v.getWidth(),y+v.getHeight());
    }
    private boolean inside(View v,float x,float y){
        return v!=null&&v.getVisibility()==VISIBLE&&rect(v).contains((int)x,(int)y);
    }
    Workspace(Home host,boolean preview){
        super(host);h=host;this.preview=preview;
        slop=ViewConfiguration.get(host).getScaledTouchSlop();
        root=h.row(true);
        header=h.row(false);header.setPadding(d(16),0,d(16),0);
        root.addView(header,h.fill(d(46)));
        viewport=new FrameLayout(h);
        root.addView(viewport,new LinearLayout.LayoutParams(-1,0,1));
        indicator=h.row(false);indicator.setGravity(Gravity.CENTER);
        root.addView(indicator,h.fill(d(38)));
        dock=h.row(false);dock.setGravity(Gravity.CENTER);
        dockGlass=new Glass(h,Glass.DOCK);dock.setBackground(dockGlass);
        LinearLayout.LayoutParams lp=h.fill(d(78));lp.setMargins(d(15),0,d(15),d(4));
        root.addView(dock,lp);addView(root);
        setClickable(true);
        if(!preview)setOnLongClickListener(v->{beginEdit();return true;});
    }
    int page(){return page;}
    void previewLimit(int limit){previewLimit=limit;}
    void original(boolean value){original=value;}
    boolean editing(){return editing;}
    boolean idleDesktop(){return !editing&&folder==null&&!tracking&&!swiping&&!dragging;}
    Board pendingBoard(){return board.copy();}
    void restyle(){
        dockGlass=new Glass(h,Glass.DOCK);
        softDesktop=null;render();
    }
    void alignInventory(){
        cancelTouch();folder=null;undo.clear();redo.clear();
        if(board!=null){
            board=board.reconcile(h.apps.keySet(),h.capacity());
            page=Math.min(page,board.pages.size()-1);
        }
    }
    void returnToEdit(){
        cancelTouch();
        folder=null;
        board=board.reconcile(h.apps.keySet(),h.capacity());
        page=Math.min(page,board.pages.size()-1);
        render();
    }
    void show(Board b,int index){
        cancelTouch();editing=false;folder=null;folderPage=0;showingDots=false;
        undo.clear();redo.clear();
        board=b==null?null:b.copy();
        page=board==null?0:Math.max(0,Math.min(index,board.pages.size()-1));
        render();
    }
    void refresh(Board b,boolean changed){
        if(editing){if(changed)render();return;}
        if(changed||board==null){show(b,page);return;}
        if(!tracking)render();
    }
    boolean closeFolder(){
        if(folder==null)return false;
        folder=null;folderPage=0;render();return true;
    }
    boolean back(){
        if(closeFolder())return true;
        if(editing){discard();return true;}
        if(page!=0){jump(0);return true;}
        return false;
    }
    private void beginEdit(){
        if(preview||editing||board==null)return;
        editing=true;
        performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
        render();
    }
    private void discard(){show(h.layout.board,Math.min(page,h.layout.board.pages.size()-1));}
    private void remember(Board old){
        if(old.fingerprint().equals(board.fingerprint()))return;
        if(preview){h.previewEdited(board.copy(),page);return;}
        if(undo.size()>=20)undo.removeFirst();
        undo.addLast(old);redo.clear();top();
    }
    private void step(Deque<Board> source,Deque<Board> target){
        if(source.isEmpty())return;
        target.addLast(board);board=source.removeLast();folder=null;
        page=Math.min(page,board.pages.size()-1);render();
    }
    private void managePages(){
        if(preview){h.previewPages();return;}
        new PagePanel(h,"桌面页面",board,page,true,(b,p)->{
            if(!editing||!b.complete(h.apps.keySet())){h.toast("应用已变化，请重新编辑");return;}
            Board before=board;board=b;page=p;remember(before);render();
        }).open();
    }
    private void commit(){
        if(!editing||dragging)return;
        Layout proposal=h.layout.copy();
        proposal.keepFolderEdits(proposal.board,board);
        proposal.accept(board.copy());proposal.syncRules();
        h.save(proposal,Math.min(page,board.pages.size()-1));
    }
    private TextView caption(String text,int size){
        TextView v=h.label(text,size,Home.WHITE,false);v.setGravity(Gravity.CENTER);
        v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        v.setShadowLayer(d(2),0,d(1),0x85091620);v.setPadding(d(1),0,d(1),0);return v;
    }
    private TextView pill(String title,Runnable action){
        TextView v=h.button(title,false,action);
        v.setTextColor(Home.WHITE);v.setBackground(h.box(0x660c1821,20));
        v.setPadding(d(14),0,d(14),0);return v;
    }
    private TextView compactButton(String label,Runnable task){
        TextView b=pill(label,task);b.setPadding(d(4),0,d(4),0);b.setTextSize(13);return b;
    }
    private void tool(String title,Runnable action,boolean enabled){
        TextView b=compactButton(title,action);b.setEnabled(enabled);b.setAlpha(enabled?1:.4f);
        header.addView(b,h.share(d(38)));
    }
    private void top(){
        header.removeAllViews();
        if(folder!=null){
            header.addView(pill("‹ 返回",this::closeFolder),-2,d(38));
            h.space(header,8);
            TextView title=caption(folder.name,19);
            title.setTypeface(Typeface.DEFAULT_BOLD);
            if((editing||preview&&!original)&&(board.dock.contains(folder)||!board.locked.contains(page))){title.setText(folder.name+"  ✎");title.setOnClickListener(v->rename());}
            header.addView(title,h.share(-1));
            if(editing)header.addView(pill("完成",this::commit),-2,d(38));
            else if(preview&&!original&&!board.dock.contains(folder))header.addView(compactButton("排布",()->h.folderRule(folder)),d(60),d(38));
            else header.addView(new Space(h),d(68),-1);
        }else if(preview){
            header.addView(compactButton(original?"返回":"原图",h::previewCompare),d(53),d(38));
            String title=original?"原布局":board.titles.getOrDefault(page,page==0?"首屏":"分类桌面");
            if(board.locked.contains(page))title+=" · 已锁";
            header.addView(caption(title+"   "+(page+1)+" / "+board.pages.size(),15),h.share(-1));
            header.addView(compactButton("总览",this::managePages),d(53),d(38));
        }else if(editing){
            tool("整理",h::organize,true);h.space(header,4);
            tool(board.locked.contains(page)?"已锁":"页面",this::managePages,true);h.space(header,4);
            tool("撤销",()->step(undo,redo),!undo.isEmpty());h.space(header,4);
            tool("重做",()->step(redo,undo),!redo.isEmpty());h.space(header,4);
            tool("取消",this::discard,true);h.space(header,4);tool("完成",this::commit,true);
        }
    }
    private void rename(){
        Tile target=folder;
        EditText input=new EditText(h);input.setText(target.name);input.setSingleLine();
        input.setSelectAllOnFocus(true);input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(12)});
        LinearLayout panel=h.row(true);panel.setPadding(d(22),d(8),d(22),0);panel.addView(input,h.fill(-2));
        h.alert().setTitle("文件夹名称").setView(panel).setNegativeButton("取消",null)
            .setPositiveButton("完成",(dialog,n)->{
                String value=input.getText().toString().trim();
                if(!value.isEmpty()&&target==folder){
                    Board before=board.copy();target.name=value;remember(before);top();
                }
            }).show();
    }
    private View face(Source src,int size){return src.folder()?Glass.folder(h,src.tile,size):h.icon(h.apps.get(src.id()));}
    private LinearLayout removable(){
        // Paint the badge above the icon without reducing its size or changing drag targets.
        LinearLayout tile=new LinearLayout(h){
            final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void dispatchDraw(Canvas c){
                super.dispatchDraw(c);
                View icon=getChildAt(0);
                float r=Math.min(d(11),icon.getWidth()*.24f);
                float x=Math.max(r+1,icon.getLeft()+r*.33f),y=Math.max(r+1,icon.getTop()+r*.33f);
                paint.setStyle(Paint.Style.FILL);paint.setColor(0x38000000);c.drawCircle(x,y+1,r+1,paint);
                paint.setColor(0xffeef0f3);c.drawCircle(x,y,r,paint);
                paint.setColor(0xff242529);c.drawRoundRect(x-.54f*r,y-.113f*r,x+.54f*r,y+.113f*r,r,r,paint);
            }
        };
        tile.setOrientation(LinearLayout.VERTICAL);return tile;
    }
    private View tile(Source source,int area,int index,boolean active){
        boolean manage=editing&&!preview&&!source.folder()&&board.editable(source);
        LinearLayout v=manage?removable():h.row(true);v.setGravity(Gravity.CENTER);
        String title=source.folder()?source.tile.name:h.apps.get(source.id()).name;
        int size=area==INSIDE?Math.min(cellSize,(folderSize-d(46))/3-d(25)):cellSize;
        size=Math.max(d(area==INSIDE?27:16),size);
        v.addView(face(source,size),size,size);
        if(area!=DOCK){
            TextView label=caption(title,12);
            label.setIncludeFontPadding(false);
            label.setAutoSizeTextTypeUniformWithConfiguration(10,12,1,android.util.TypedValue.COMPLEX_UNIT_SP);
            v.addView(label,h.fill(area==INSIDE?d(21):captionHeight));
        }
        if(active){
            v.setContentDescription(source.folder()?"文件夹 "+title:title);
            if(manage)v.setAccessibilityDelegate(new View.AccessibilityDelegate(){
                @Override public void onInitializeAccessibilityNodeInfo(View view,android.view.accessibility.AccessibilityNodeInfo node){
                    super.onInitializeAccessibilityNodeInfo(view,node);
                    node.addAction(new android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction(
                        android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK,"管理应用"));
                }
            });
            v.setOnClickListener(view->activate(source));
            if(!preview)v.setOnLongClickListener(view->{beginEdit();return true;});
            slots.add(new Slot(area,index,v,source));
            if(editing&&board.editable(source)){
                RotateAnimation wobble=new RotateAnimation(-1.65f,1.65f,Animation.RELATIVE_TO_SELF,.5f,Animation.RELATIVE_TO_SELF,.5f);
                wobble.setDuration(126+index%3*11);wobble.setStartOffset(index%4*30L);
                wobble.setRepeatMode(Animation.REVERSE);wobble.setRepeatCount(Animation.INFINITE);
                wobble.setInterpolator(new AccelerateDecelerateInterpolator());v.startAnimation(wobble);
            }
        }
        return v;
    }
    private void activate(Source source){
        if(source.folder()){
            softDesktop=Glass.defocus(h,root);
            folder=source.tile;folderPage=0;render();
            grid.setScaleX(.79f);grid.setScaleY(.79f);grid.setAlpha(.5f);
            grid.animate().scaleX(1).scaleY(1).alpha(1).setDuration(185).setInterpolator(new DecelerateInterpolator()).start();return;
        }
        if(original)return;
        Home.App a=h.apps.get(source.id());
        if(editing){
            if(!board.editable(source)){h.toast("请先解锁页面");return;}
            AppActions.open(h,a,()->{
                if(!editing||preview||!board.has(source))return;
                Board before=board.copy();
                if(!board.toShelf(source)){h.toast("移出此项会改变锁定页的位置，请先解锁");return;}
                folder=null;page=Math.min(page,board.pages.size()-1);
                remember(before);render();
            });
            return;
        }
        if(preview)h.inspect(a);else h.launch(a);
    }
    private int start(){return folder==null?page:folderPage;}
    private int count(){
        if(folder!=null)return (folder.ids.size()+FOLDER_SIZE-1)/FOLDER_SIZE;
        boolean extra=preview&&dragging&&!original&&(previewLimit==0||board.pages.size()<previewLimit);
        return board.pages.size()+(editing||extra?1:0);
    }
    private LinearLayout buildGrid(int number,boolean active){
        LinearLayout box=h.row(true);
        boolean open=folder!=null;int columns=open?3:Layout.COLUMNS;
        int rows=open?3:Layout.HOME_ROWS;
        List<Tile> cells=!open&&number<board.pages.size()?board.pages.get(number):Collections.emptyList();
        if(open){box.setBackground(new Glass(h,Glass.OPEN));box.setPadding(d(12),d(14),d(12),d(28));}
        for(int y=0;y<rows;y++){
            LinearLayout line=h.row(false);
            for(int x=0;x<columns;x++){
                int i=y*columns+x;
                Source key=null;
                if(open&&number*FOLDER_SIZE+i<folder.ids.size())key=new Source(folder,folder.ids.get(number*FOLDER_SIZE+i));
                if(!open&&i<cells.size())key=new Source(cells.get(i),null);
                line.addView(key==null?new Space(h):tile(key,open?INSIDE:DESKTOP,i,active),h.share(-1));
            }
            box.addView(line,new LinearLayout.LayoutParams(-1,0,1));
        }
        return box;
    }
    private void attachGrid(View v){
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER);
        if(folder!=null){
            lp.width=folderSize;lp.height=folderSize;
        }else {
            int margin=Math.round(screenWidth()*.042f);lp.setMargins(margin,0,margin,0);
        }
        viewport.addView(v,lp);
    }
    private int screenWidth(){return gridWidth>0?gridWidth:getResources().getDisplayMetrics().widthPixels;}
    private int screenHeight(){return gridHeight>0?gridHeight:d(getResources().getConfiguration().screenHeightDp)-(preview?d(131):0);}
    private void geometry(){
        int width=screenWidth(),height=screenHeight();
        boolean hasDock=folder==null&&(!board.dock.isEmpty()||editing);
        boolean toolbar=editing||preview;
        int edge=Math.round(width*.039f);
        int inset=folder!=null?0:preview?d(6):Math.min(d(17),edge);
        // The ordinary home screen only reserves the system status bar above the first row.
        int headerHeight=toolbar?d(46):0;
        int top=preview?d(1):editing?d(4):0;
        int dotsHeight=folder!=null?0:preview?d(30):
            Math.min(Math.min(d(66),Math.round(width*.142f)),Math.max(d(32),Math.round(height*.075f)));
        int dockHeight=hasDock?Math.min(Math.min(d(preview?86:124),Math.round(width*(preview?.207f:.265f))),
            Math.round(height*(preview?.132f:.147f))):0;
        header.setVisibility(toolbar?VISIBLE:GONE);
        header.getLayoutParams().height=headerHeight;
        root.setPadding(0,top,0,folder==null?inset:0);
        LinearLayout.LayoutParams lp=h.fill(dockHeight);lp.setMargins(edge,0,edge,0);dock.setLayoutParams(lp);
        int inside=Math.round(width*.026f);
        dock.setPadding(inside,0,inside,0);dock.setBackground(dockGlass);
        int available=(height-inset-headerHeight-top-dockHeight-dotsHeight)/Layout.HOME_ROWS;
        captionHeight=Layout.clamp(Math.round(available*.27f),d(15),d(21));
        int preferred=Math.min(d(preview?54:75),Math.round(width*(preview?.136f:.154f)));
        cellSize=Layout.clamp(available-captionHeight-d(4),d(16),preferred);
        if(hasDock)cellSize=Math.max(1,Math.min(cellSize,dockHeight-d(12)));
        folderSize=Math.max(d(172),Math.min(Math.min(d(398),Math.round(width*.84f)),height-headerHeight-top-d(26)));
        indicator.getLayoutParams().height=folder==null?dotsHeight:d(32);
        indicator.setTranslationY(folder==null?0:-(height-headerHeight-top-d(32)-folderSize)/2f-d(32));
    }
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        // Both the home and weighted preview receive their final bounds from their parent.
        // Size the tiles before measuring children so a resize never draws the previous grid.
        int width=MeasureSpec.getSize(widthSpec),height=MeasureSpec.getSize(heightSpec);
        if(!tracking&&MeasureSpec.getMode(widthSpec)==MeasureSpec.EXACTLY&&MeasureSpec.getMode(heightSpec)==MeasureSpec.EXACTLY
                &&width>0&&height>0&&(width!=gridWidth||height!=gridHeight)){
            gridWidth=width;gridHeight=height;
            if(board!=null)render();
        }
        super.onMeasure(widthSpec,heightSpec);
    }
    private void render(){
        for(Slot s:slots)s.view.clearAnimation();
        slots.clear();viewport.removeAllViews();dock.removeAllViews();indicator.removeAllViews();header.removeAllViews();
        neighbor=null;neighborDirection=0;dock.setVisibility(GONE);grid=null;
        if(board==null){
            ProgressBar spinner=new ProgressBar(h);
            viewport.addView(spinner,new FrameLayout.LayoutParams(d(34),d(34),Gravity.CENTER));
            return;
        }
        if(folder==null)softDesktop=null;
        setBackground(softDesktop);
        if(isAttachedToWindow())h.backdrop(folder!=null);
        geometry();top();
        if(folder!=null&&!editing&&!preview){
            TextView name=caption(folder.name,26);name.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));
            name.setTranslationY(-folderSize*.5f-d(40));
            viewport.addView(name,new FrameLayout.LayoutParams(-1,d(52),Gravity.CENTER));
        }
        grid=buildGrid(start(),true);attachGrid(grid);
        if(folder==null&&(!board.dock.isEmpty()||editing)){
            dock.setVisibility(VISIBLE);
            for(int i=0;i<board.dock.size();i++)dock.addView(tile(new Source(board.dock.get(i),null),DOCK,i,true),h.share(-1));
            if(board.dock.isEmpty())dock.addView(caption("拖入应用或文件夹  ·  最多四个位置",13),h.share(-1));
        }
        navigation();
    }
    private void navigation(){
        indicator.removeAllViews();removeCallbacks(restSearch);
        if(!editing&&!preview&&folder==null&&!showingDots){
            indicator.addView(Finder.pill(h),d(76),d(29));return;
        }
        if(showingDots&&!editing&&!preview&&folder==null)postDelayed(restSearch,1650);
        int n=count();
        if(editing&&folder==null){
            TextView appearance=pill("外观",h::appearanceSettings);
            appearance.setTextSize(14);
            indicator.addView(appearance,d(64),d(32));h.space(indicator,12);
        }
        if(n>1){
            int width=Math.min(28,Math.max(10,(getResources().getConfiguration().screenWidthDp-(editing?116:40))/n));
            for(int i=0;i<n;i++){
                final int p=i;
                FrameLayout hit=new FrameLayout(h);View dot=new View(h);
                boolean plus=folder==null&&p==board.pages.size();
                if(plus)dot=caption("＋",15);
                else dot.setBackground(h.box(i==start()?0xffffffff:0x88ffffff,5));
                hit.addView(dot,new FrameLayout.LayoutParams(d(plus?16:7),d(plus?18:7),Gravity.CENTER));
                hit.setContentDescription(plus?"新建一屏":"第 "+(i+1)+" 屏");hit.setSelected(i==start());
                hit.setOnClickListener(v->jump(p));indicator.addView(hit,d(width),-1);
            }
        }
    }
    private void restoreSearch(){
        if(editing||preview||folder!=null||board==null)return;
        if(tracking){postDelayed(restSearch,300);return;}
        showingDots=false;navigation();
    }
    private boolean tracking,dragging,swiping,held,escaped;
    private float x0,y0,x,y;
    private Slot down;
    private Source source;
    private View ghost;
    private int edge;
    private Tile hover,ready;
    private View painted;
    private final List<View> range=new ArrayList<>();
    private TextView hint;
    private int blockPage=-1,blockIndex;
    private boolean insert;
    private final Runnable hold=this::onHold;
    private final Runnable combine=this::onCombine;
    private void onHold(){
        if(!tracking||swiping||dragging||original)return;
        held=true;if(!preview)beginEdit();
        if(down!=null)lift();
    }
    private void onCombine(){
        if(!dragging||hover==null)return;
        ready=hover;
        if(painted!=null){
            painted.setBackground(h.box(0x99d1ffe2,20));
            painted.animate().scaleX(.88f).scaleY(.88f).setDuration(125).start();
        }
        performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
    }
    private final Runnable turn=new Runnable(){
        @Override public void run(){
            if(!dragging||edge==0)return;
            int next=start()+edge;
            if(next<0||next>=count())return;
            clearTarget();jump(next);
            performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
            postDelayed(this,820);
        }
    };
    private void jump(int number){
        if(number<0||number>=count()||number==start())return;
        int before=start();
        showingDots=!editing&&!preview&&folder==null;
        if(folder==null)page=number;else folderPage=number;
        render();
        if(!dragging){
            grid.setTranslationX((number>before?1:-1)*getWidth()*.4f);
            grid.animate().translationX(0).setDuration(175).setInterpolator(new DecelerateInterpolator()).start();
        }else fadeSource();
    }
    private void swipe(float dx){
        int direction=dx<0?1:-1,next=start()+direction;
        if(neighborDirection!=direction){
            if(neighbor!=null)viewport.removeView(neighbor);
            neighbor=null;neighborDirection=direction;
            if(next>=0&&next<count()){
                neighbor=buildGrid(next,false);attachGrid(neighbor);
            }
        }
        grid.animate().cancel();
        grid.setTranslationX(neighbor==null?dx*.18f:dx);
        if(neighbor!=null)neighbor.setTranslationX(direction*getWidth()+dx);
    }
    private void settle(boolean cancel){
        float dx=x-x0;
        boolean change=!cancel&&neighbor!=null&&Math.abs(dx)>Math.max(d(40),getWidth()*.12f);
        float offset=grid.getTranslationX()+(change?neighborDirection*getWidth():0);
        if(change){
            showingDots=!editing&&!preview&&folder==null;
            if(folder==null)page+=neighborDirection;else folderPage+=neighborDirection;
            render();grid.setTranslationX(offset);
        }else if(neighbor!=null){
            viewport.removeView(neighbor);neighbor=null;neighborDirection=0;
        }
        grid.animate().translationX(0).setDuration(175).setInterpolator(new DecelerateInterpolator()).start();
    }
    private Slot hit(float x,float y){
        for(Slot s:slots)if(inside(s.view,x,y))return s;
        return null;
    }
    private int indexAt(float x,float y){
        Rect bounds=rect(grid);
        if(folder!=null){
            bounds.left+=grid.getPaddingLeft();bounds.right-=grid.getPaddingRight();
            bounds.top+=grid.getPaddingTop();bounds.bottom-=grid.getPaddingBottom();
        }
        int columns=folder==null?Layout.COLUMNS:3,rows=folder==null?Layout.HOME_ROWS:3;
        int col=(int)((x-bounds.left)*columns/Math.max(1,bounds.width()));
        int row=(int)((y-bounds.top)*rows/Math.max(1,bounds.height()));
        return Math.min(rows-1,Math.max(0,row))*columns+Math.min(columns-1,Math.max(0,col));
    }
    private View slotView(int zone,int index){
        for(Slot s:slots)if(s.area==zone&&s.index==index)return s.view;
        return null;
    }
    private void fadeSource(){
        for(Slot slot:slots){
            Source s=slot.source;
            if(s.tile==source.tile&&Objects.equals(s.member,source.member))slot.view.setAlpha(.2f);
        }
    }
    private void lift(){
        if(down==null||!board.has(down.source)||dragging)return;
        if(!board.editable(down.source)){h.toast("此屏已锁定，可在页面总览中解锁");return;}
        source=down.source;dragging=true;fadeSource();
        if(preview&&folder==null)navigation();
        ghost=face(source,d(65));ghost.setElevation(d(12));ghost.setAlpha(.96f);
        ghost.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        addView(ghost,new FrameLayout.LayoutParams(d(65),d(65)));
        ghost.setX(x-d(32));ghost.setY(y-d(47));
        ghost.setScaleX(.88f);ghost.setScaleY(.88f);
        ghost.animate().scaleX(1.05f).scaleY(1.05f).setDuration(110).start();
    }
    private void clearTarget(){
        removeCallbacks(combine);hover=null;ready=null;
        blockPage=-1;
        for(View cell:range)cell.setBackground(null);
        range.clear();
        if(hint!=null){removeView(hint);hint=null;}
        if(painted!=null){
            painted.animate().cancel();painted.setScaleX(1);painted.setScaleY(1);
            painted.setBackground(null);painted=null;
        }
        dock.setBackground(dockGlass);
    }
    private void markRange(int start,int length,int tint){
        for(int index=start;index<start+length;index++){
            View cell=slotView(DESKTOP,index);
            if(cell!=null){range.add(cell);cell.setBackground(h.box(tint,16));}
        }
    }
    private void hint(String text){
        if(hint==null){
            hint=caption(text,13);hint.setBackground(h.box(0xe01d3538,17));
            hint.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
            addView(hint,new FrameLayout.LayoutParams(d(146),d(34),Gravity.TOP|Gravity.CENTER_HORIZONTAL));
        }
        hint.setText(text);hint.setY(y>d(158)?Math.max(d(48),y-d(96)):y+d(42));
    }
    private int outsideSlot(View target,int index){
        if(source.whole()||target==null||board.pageOf(source.tile)!=page||board.width(source.tile)<=1)return -1;
        Rect cell=rect(target);
        if(Math.abs(x-cell.centerX())>cellSize*.45f||Math.abs(y-cell.centerY()+d(9))>cellSize*.55f)return -1;
        int pos=index-board.pages.get(page).indexOf(source.tile)-1;
        return pos>=0&&pos<source.tile.direct.size()?pos:-1;
    }
    private boolean groupHover(int index,View cell){
        if(!source.folder()||board.pageOf(source.tile)<0)return false;
        boolean gap=cell==null||Math.abs(x-rect(cell).centerX())>rect(cell).width()*.35f;
        if(board.width(source.tile)==1&&(gap||board.blockAt(page,index)<0))return false;
        if(gap&&cell!=null&&x>rect(cell).centerX())index++;
        if(blockPage==page&&blockIndex==index&&gap==insert)return true;
        clearTarget();blockPage=page;blockIndex=index;insert=gap;
        Board.Transfer plan=board.transfer(source.tile,page,index,gap);
        if(plan==null){
            if(page!=board.pageOf(source.tile)||board.blockAt(page,index)!=board.pages.get(page).indexOf(source.tile))
                hint("整组无法放在此处");
            return true;
        }
        if(plan.from==page)markRange(plan.i,plan.n,0x40c6eefc);
        if(plan.insert){
            markRange(plan.j,plan.n,0x56d1ffe2);
            hint("整组插入第 "+(page+1)+" 屏");
        }else{
            markRange(plan.j,plan.m,0x77c6ffd9);
            hint(plan.row?"交换整行":"交换两组");
        }
        return true;
    }
    private void setEdge(int direction){
        if(edge==direction)return;
        removeCallbacks(turn);edge=direction;
        if(edge!=0)postDelayed(turn,510);
    }
    private void drag(){
        ghost.setX(x-d(32));ghost.setY(y-d(47));
        int direction=x<d(24)?-1:x>getWidth()-d(24)?1:0;
        if(folder!=null){
            Rect frame=rect(grid);
            if(!frame.contains((int)x,(int)y)){
                clearTarget();folder=null;folderPage=0;render();fadeSource();
                // A quick release just beyond the glass edge can precede the next layout pass.
                if(root.getWidth()>0&&root.getHeight()>0){
                    root.measure(MeasureSpec.makeMeasureSpec(root.getWidth(),MeasureSpec.EXACTLY),
                        MeasureSpec.makeMeasureSpec(root.getHeight(),MeasureSpec.EXACTLY));
                    root.layout(0,0,root.getMeasuredWidth(),root.getMeasuredHeight());
                }
            }else{
                direction=x<frame.left+d(20)&&folderPage>0?-1:x>frame.right-d(20)&&folderPage+1<count()?1:0;
            }
        }
        boolean bottom=inside(dock,x,y);
        setEdge(bottom?0:direction);
        if(edge!=0){clearTarget();return;}
        if(!bottom&&(!inside(grid,x,y)||folder==null&&board.locked.contains(page))){clearTarget();return;}
        Slot over=bottom?hit(x,y):null;
        int index=bottom?(over==null?-1:over.index):indexAt(x,y);
        View next=slotView(bottom?DOCK:folder==null?DESKTOP:INSIDE,index);
        if(!bottom&&folder==null&&groupHover(index,next))return;
        if(!bottom&&folder==null&&outsideSlot(next,index)>=0){
            if(next!=painted||hint==null){
                clearTarget();painted=next;painted.setBackground(h.box(0x77c6ffd9,20));
                hint("换到夹外");
            }
            return;
        }
        Tile candidate=null;
        if(next!=null&&folder==null&&!source.folder()&&(bottom||page<board.pages.size())){
            Tile target=bottom?board.dock.get(index):board.pages.get(page).get(index);
            Rect bounds=rect(next);
            if(target!=source.tile&&Math.abs(x-bounds.centerX())<cellSize*.42f&&Math.abs(y-bounds.centerY()+(bottom?0:d(9)))<cellSize*.55f)
                candidate=target;
        }
        if(next==painted&&candidate==hover&&blockPage<0&&hint==null)return;
        clearTarget();painted=next;
        if(next!=null)next.setBackground(h.box(0x35ffffff,20));
        hover=candidate;
        if(hover!=null){
            if(hover.folder())combine.run();
            else postDelayed(combine,480);
        }
    }
    private void drop(){
        if(!board.has(source))return;
        if(folder!=null){
            if(inside(grid,x,y))board.reorderMember(source,folderPage*FOLDER_SIZE+indexAt(x,y));
            return;
        }
        if(ready!=null&&painted!=null&&inside(painted,x,y)){
            String label="新文件夹";
            String category=h.apps.get(source.id()).auto;
            if(category.equals(h.apps.get(ready.id()).auto))label=category;
            if(board.join(source,ready,label)){
                if(!board.dock.contains(ready))page=board.pageOf(ready);
            }else h.toast("无法合并，请检查页面锁定");
        }else if(inside(dock,x,y)){
            Rect r=rect(dock);
            boolean internal=source.whole()&&board.dock.contains(source.tile);
            int n=board.dock.size()+(internal?0:1);
            int index=(int)((x-r.left-dock.getPaddingLeft())*n/Math.max(1,r.width()-dock.getPaddingLeft()-dock.getPaddingRight()));
            if(!board.toDock(source,index))h.toast(!internal&&board.dock.size()>=Layout.LIMIT?"底栏已满，可先移出一项或将应用叠放成文件夹":"无法移出，请检查页面锁定");
        }else if(inside(viewport,x,y)||inside(indicator,x,y)){
            int at=indexAt(x,y);
            int swap=outsideSlot(slotView(DESKTOP,at),at);
            if(swap>=0){
                board.swapDirect(source.tile,source.member,swap);
            }else if(blockPage==page||source.folder()&&board.width(source.tile)>1){
                int index=blockPage==page?blockIndex:indexAt(x,y);
                boolean gap=blockPage!=page||insert;
                if(board.moveBlock(source.tile,page,index,gap))page=board.pageOf(source.tile);
                else if(page!=board.pageOf(source.tile)||board.blockAt(page,index)!=board.pages.get(page).indexOf(source.tile))
                    h.toast("整组放不下或页面已锁定");
            }else{
                Tile moved=board.place(source,page,indexAt(x,y));
                if(moved!=null)page=board.pageOf(moved);
                else h.toast("请先解锁页面");
            }
        }
        page=Math.max(0,Math.min(page,board.pages.size()-1));
    }
    void cancelTouch(){
        // Let an active gesture keep its hit targets through a transient inset change.
        if(tracking&&(gridWidth!=getMeasuredWidth()||gridHeight!=getMeasuredHeight()))requestLayout();
        removeCallbacks(hold);setEdge(0);clearTarget();
        if(ghost!=null){removeView(ghost);ghost=null;}
        if(down!=null)down.view.setPressed(false);
        boolean redraw=swiping||dragging;
        tracking=dragging=swiping=held=escaped=false;down=null;source=null;
        if(preview&&board!=null)page=Math.min(page,board.pages.size()-1);
        if(redraw&&board!=null)render();
    }
    @Override protected void onDetachedFromWindow(){cancelTouch();removeCallbacks(restSearch);super.onDetachedFromWindow();}
    @Override protected void onAttachedToWindow(){
        super.onAttachedToWindow();h.backdrop(folder!=null);
    }
    @Override public boolean dispatchTouchEvent(MotionEvent e){
        int what=e.getActionMasked();
        if(what==MotionEvent.ACTION_DOWN){
            h.hideUpdateHint();
            if(tracking)cancelTouch();
            x=x0=e.getX();y=y0=e.getY();
            if(grid==null||inside(header,x,y)||inside(indicator,x,y))return super.dispatchTouchEvent(e);
            tracking=true;down=hit(x,y);
            if(down!=null)down.view.setPressed(true);
            if(!original&&!editing&&(!preview||down!=null))postDelayed(hold,ViewConfiguration.getLongPressTimeout());
            return true;
        }
        if(!tracking)return super.dispatchTouchEvent(e);
        x=e.getX();y=e.getY();
        if(what==MotionEvent.ACTION_CANCEL||what==MotionEvent.ACTION_POINTER_DOWN){
            cancelTouch();return true;
        }
        if(what==MotionEvent.ACTION_MOVE){
            float dx=x-x0,dy=y-y0;
            if(Math.hypot(dx,dy)>slop){
                removeCallbacks(hold);
                if(down!=null)down.view.setPressed(false);
                if(!dragging&&!swiping&&!escaped){
                    if(editing&&down!=null)lift();
                    else if(Math.abs(dx)>Math.abs(dy))swiping=true;
                    else escaped=true;
                }
            }
            if(dragging)drag();else if(swiping)swipe(dx);
            return true;
        }
        if(what==MotionEvent.ACTION_UP){
            removeCallbacks(hold);
            if(dragging){
                if(Math.hypot(x-x0,y-y0)>slop){
                    Board old=board.copy();drag();drop();remember(old);
                }
                cancelTouch();
            }else if(swiping){
                settle(false);swiping=false;cancelTouch();
            }else{
                Slot click=down;boolean tap=!held&&!escaped&&Math.hypot(x-x0,y-y0)<=slop;
                boolean find=escaped&&!held&&!editing&&!preview&&folder==null&&y-y0>d(68)
                    &&y-y0>Math.abs(x-x0)*1.4f&&inside(viewport,x0,y0);
                cancelTouch();
                if(find)Finder.show(h);
                else if(tap){
                    if(click!=null)click.view.performClick();
                    else if(folder!=null&&!inside(grid,x,y))closeFolder();
                }
            }
            return true;
        }
        return true;
    }
}
