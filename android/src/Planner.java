package com.aosorter.home;

import android.app.*;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import android.text.*;
import org.json.JSONException;
import java.util.*;

/** One editor, one draft. Only the layout that was actually previewed can be applied. */
final class Planner extends FrameLayout {
    private final Home h;
    private final boolean compactHeight;
    private final Layout draft;
    private final LinearLayout editor,list,modes,styles,strategies,extras;
    private final ScrollView scroll;
    private final EditText search;
    private final LinearLayout searchControls;
    private final TextView options,pagesButton,batch,guide,commit;
    private Board original;
    private Arrangement.Data data;
    private boolean comparing,tighter;
    private int previewPacking,folded;
    private TextView summary,applyButton;
    private ImageButton undoButton,redoButton;
    private final Deque<Change> undo=new ArrayDeque<>(),redo=new ArrayDeque<>();
    private static final class Change {
        String layout;Board board;int page,packing,folded;boolean tighter;
    }
    private final Set<String> chosen=new LinkedHashSet<>();
    private Map<String,String> details;
    private boolean multiple;
    private int filter;
    private static final int PENDING=5;
    private Dialog sheet;
    private Workspace preview;
    private LinearLayout previewStyles;
    private Board proposed;
    private Change paused;
    private final LinearLayout filters;

    private int d(int n){return h.dp(n);}
    private TextView text(String s,int size,int color,boolean bold){return h.label(s,size,color,bold);}
    private void space(LinearLayout v,int n){h.space(v,n);}
    Planner(Home host,Layout pending){
        super(host);h=host;draft=pending;original=pending.board.copy();
        compactHeight=OrganizerUI.shortScreen(h);
        editor=h.row(true);editor.setBackgroundColor(Home.GROUPED);editor.setFocusableInTouchMode(true);
        int margin=h.getResources().getConfiguration().screenWidthDp<350?12:17;
        LinearLayout head=h.row(false);
        head.setPadding(d(margin-6),0,d(margin-8),0);
        TextView back=OrganizerUI.link(h,"返回",false,this::back);
        back.setCompoundDrawablesWithIntrinsicBounds(OrganizerUI.symbol(h,OrganizerUI.BACK,Home.BLUE,22),null,null,null);
        OrganizerUI.fit(back,12,16);head.addView(back,d(66),d(44));
        head.addView(new Space(h),h.share(1));
        TextView appearance=OrganizerUI.link(h,"桌面外观",false,()->{hideInput();h.appearanceSettings();});
        OrganizerUI.fit(appearance,12,16);head.addView(appearance,d(84),d(44));
        batch=OrganizerUI.link(h,"多选",false,this::toggleSelection);
        OrganizerUI.fit(batch,12,16);head.addView(batch,d(52),d(44));
        head.addView(OrganizerUI.iconButton(h,"桌面设置",OrganizerUI.MORE,24,()->{hideInput();h.settings();}),d(44),d(44));
        editor.addView(head,h.fill(d(46)));
        scroll=new ScrollView(h);scroll.setVerticalScrollBarEnabled(false);scroll.setFillViewport(true);
        LinearLayout content=h.row(true);content.setPadding(d(margin),0,d(margin),d(14));
        scroll.addView(content,new ScrollView.LayoutParams(-1,-2));
        editor.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));

        space(content,compactHeight?3:5);
        searchControls=h.row(true);searchControls.setBackgroundColor(Home.GROUPED);
        searchControls.setOutlineProvider(null);searchControls.setTranslationZ(d(1));
        searchControls.setPadding(0,d(5),0,d(1));
        scroll.setOnScrollChangeListener((v,x,y,oldX,oldY)->pinSearch(y));
        strategies=h.row(false);content.addView(strategies,h.fill(d(36)));space(content,compactHeight?8:13);
        LinearLayout box=OrganizerUI.group(h);
        modes=OrganizerUI.setting(h,box,OrganizerUI.CATEGORY,"分类");
        styles=OrganizerUI.setting(h,box,OrganizerUI.ARRANGE,"排版");
        extras=h.row(true);OrganizerUI.divider(h,extras,51);
        Runnable openSettings=()->{hideInput();new PlanSettings(h,draft,original,this::update).open();};
        Runnable openPages=()->{hideInput();new ScenePanel(h,draft,this::update).open();};
        LinearLayout links=h.row(!compactHeight);extras.addView(links,h.fill(-2));
        if(compactHeight){
            options=pagesButton=null;
            OrganizerUI.quickLink(h,links,OrganizerUI.SLIDERS,"整理设置","整理设置",openSettings);
            View separator=new View(h);separator.setBackgroundColor(OrganizerUI.LINE);links.addView(separator,1,d(23));
            OrganizerUI.quickLink(h,links,OrganizerUI.PAGES,"独立页","独立页面",openPages);
        }else{
            options=OrganizerUI.value(h,links,OrganizerUI.SLIDERS,"整理设置","整理设置",openSettings);
            pagesButton=OrganizerUI.value(h,links,OrganizerUI.PAGES,"独立页","独立页面",openPages);
        }
        box.addView(extras,h.fill(-2));content.addView(box,h.fill(-2));
        space(content,compactHeight?6:12);
        FrameLayout searchBar=new FrameLayout(h);
        search=new EditText(h);search.setHint("搜索应用或分类");
        search.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);OrganizerUI.searchField(h,search);
        searchBar.addView(search,-1,-1);OrganizerUI.searchClear(h,searchBar,search);
        searchControls.addView(searchBar,h.fill(d(40)));
        filters=h.row(false);searchControls.addView(filters,h.fill(d(44)));
        content.addView(searchControls,h.fill(-2));
        list=h.row(true);content.addView(list,h.fill(-2));
        LinearLayout bar=h.row(true);bar.setPadding(d(margin),d(compactHeight?6:9),d(margin),d(compactHeight?9:15));
        bar.setBackgroundColor(0xfff9f9fb);
        guide=text("",13,Home.MUTED,false);guide.setGravity(Gravity.CENTER);
        guide.setSingleLine(false);guide.setMaxLines(2);guide.setPadding(0,d(1),0,d(8));bar.addView(guide,h.fill(-2));
        commit=OrganizerUI.primary(h,"预览布局",this::next);bar.addView(commit,h.fill(d(50)));
        OrganizerUI.divider(h,editor,0);editor.addView(bar,h.fill(-2));
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int st,int c,int a){}
            public void onTextChanged(CharSequence s,int st,int f,int c){}
            public void afterTextChanged(Editable s){drawList();scrollToSearch();}
        });
        search.setOnFocusChangeListener((v,focused)->{if(focused)scrollToSearch();});
        search.setOnEditorActionListener((v,action,event)->{
            if(action!=EditorInfo.IME_ACTION_SEARCH)return false;
            hideInput();scrollToSearch();return true;
        });
        scroll.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            // Even an empty result needs enough scroll range to keep the search field in place.
            int min=Math.max(0,b-t-searchControls.getHeight()-content.getPaddingBottom());
            if(list.getMinimumHeight()!=min)list.setMinimumHeight(min);
            pinSearch(scroll.getScrollY());
            if(search.hasFocus()&&b-t!=ob-ot)scrollToSearch();
        });
        addView(editor);editor.requestFocus();refresh(true);
    }
    private void pinSearch(int y){
        searchControls.setTranslationY(Math.max(0,y-searchControls.getTop()));
    }
    private void scrollToSearch(){scroll.post(()->scroll.scrollTo(0,searchControls.getTop()));}
    private void segments(LinearLayout parent,String[] labels,int selection,java.util.function.IntConsumer click){
        OrganizerUI.segments(h,parent,labels,selection,click);
    }
    void refresh(boolean changed){
        details=h.details();data=h.planningData();
        draft.retain(h.apps.keySet());chosen.retainAll(h.apps.keySet());
        if(changed){
            dismissSheet();
            original=original.reconcile(h.apps.keySet(),h.capacity());
            draft.board=draft.board.reconcile(h.apps.keySet(),h.capacity());
            undo.clear();redo.clear();paused=null;
        }
        if(changed&&preview!=null){edit();paused=null;h.toast("应用列表已变化，请重新预览");return;}
        if(preview==null)update();
    }
    private void update(){
        segments(strategies,Layout.MODES,draft.mode,i->{
            draft.mode=i;filter=0;scroll.scrollTo(0,0);update();
        });
        segments(modes,new String[]{"精简分类","详细分类"},draft.compact?0:1,i->{draft.compact=i==0;update();});
        styleSelector(styles);
        extras.setVisibility(draft.mode==Layout.LOCAL?GONE:VISIBLE);
        String[] names={"全部","首屏 "+draft.pins.size(),"常用 "+draft.frequent.size(),"底栏 "+draft.favorites.size(),"回收 "+draft.hidden.size()};
        int pending=0;
        for(Home.App app:h.apps.values())if(pending(app))pending++;
        if(pending>0||filter==PENDING){
            names=Arrays.copyOf(names,PENDING+1);
            names[PENDING]="待分类 "+pending;
        }
        OrganizerUI.tabs(h,filters,names,filter,i->{filter=i;update();scrollToSearch();});
        String first=draft.frozen(0)?"首屏锁定":draft.keepHome?"保留首屏":"首屏 "+Math.min(h.capacity(),Math.max(draft.homeSize,draft.pins.size()))+" 个";
        if(!compactHeight){
            options.setText(first+" · "+(draft.target==0?"自动":"≤ "+draft.target+" 屏"));
            pagesButton.setText(draft.scenes.isEmpty()?"未设置":draft.scenes.size()+" 页");
        }
        batch.setText(multiple?"取消":"多选");
        guide.setText(multiple?"轻点图标选择多个应用":filter==4?"回收区只隐藏图标，不会卸载应用":
            draft.mode==Layout.LOCAL?"只整理原屏内的应用，保留首屏和现有文件夹":
            draft.mode==Layout.COLOR?"按图标主色排序，常用应用紧跟色夹":"轻点应用，设置首屏、常用或分类");
        guide.setVisibility(multiple||filter==4||draft.mode>=Layout.LOCAL?VISIBLE:GONE);
        commit.setText(multiple?"批量设置  ·  已选 "+chosen.size()+" 项":"预览布局");
        drawList();
    }
    private void styleSelector(LinearLayout v){
        if(draft.mode==Layout.LOCAL){
            v.removeAllViews();v.setBackground(null);v.setPadding(0,0,0,0);
            TextView info=text("仅在各自屏内按分类排列",13,Home.MUTED,false);
            info.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);v.addView(info,h.share(-1));return;
        }
        if(draft.mode==Layout.COLOR){
            String start=draft.firstColor<0?"起始颜色":Palette.NAMES[draft.firstColor]+"起";
            segments(v,new String[]{"全部平铺","同色入夹",start+" ▾"},draft.colorFolders?1:0,i->{
                if(i==2)Panels.color(h,draft.firstColor,n->modify(()->draft.firstColor=n));
                else modify(()->draft.colorFolders=i==1);
            });return;
        }
        int active=v==previewStyles?previewPacking:draft.packing;
        String selected=active>=2?Layout.STYLES[active]:"更多";
        segments(v,new String[]{"左夹右三","双类并排",selected+" ▾"},Math.min(2,active),i->{
            if(i==2)Panels.choose(h,"收纳方式",Layout.STYLES,active,n->modify(()->draft.packing=n));
            else modify(()->draft.packing=i);
        });
    }
    private String category(String id){return draft.category(id,details,h.broad);}
    private boolean pending(Home.App app){
        return Home.OTHER.equals(app.auto)&&!draft.manual.containsKey(app.id)&&!draft.hidden.contains(app.id);
    }
    private void drawList(){
        list.removeAllViews();
        String q=search.getText().toString().trim().toLowerCase(Locale.ROOT);
        Map<String,List<Home.App>> groups=new LinkedHashMap<>();
        for(Home.App app:h.apps.values()){
            String id=app.id;
            if((filter==1&&!draft.pins.contains(id))||(filter==2&&!draft.frequent.contains(id))||
               (filter==3&&!draft.favorites.contains(id))||(filter==4)!=draft.hidden.contains(id)||
               (filter==PENDING&&!pending(app)))continue;
            String cat=category(id);
            Board.Tile tile=draft.board.find(id);
            if(tile==null)tile=draft.board.inDock(id);
            String folder=tile!=null&&tile.folder()?tile.name:"";
            if(!q.isEmpty()&&!(app.name+" "+cat+" "+app.auto+" "+folder+" "+app.target.getPackageName()).toLowerCase(Locale.ROOT).contains(q))continue;
            groups.computeIfAbsent(cat,x->new ArrayList<>()).add(app);
        }
        int edge=h.getResources().getConfiguration().screenWidthDp<350?44:51;
        for(Map.Entry<String,List<Home.App>> entry:groups.entrySet()){
            List<Home.App> members=entry.getValue();
            LinearLayout head=h.row(false);head.setPadding(d(4),d(5),d(6),0);
            TextView title=text(filter==PENDING?"暂未识别":entry.getKey(),17,Home.INK,true);
            head.addView(title,h.share(-1));
            head.addView(text(String.valueOf(members.size()),14,Home.MUTED,false),-2,-1);
            list.addView(head,h.fill(d(compactHeight?35:42)));
            LinearLayout block=OrganizerUI.group(h);block.setPadding(d(3),d(6),d(3),d(6));
            list.addView(block,h.fill(-2));
            LinearLayout line=null;
            for(int i=0;i<members.size();i++){
                if(i%Layout.COLUMNS==0){line=h.row(false);block.addView(line,h.fill(d(edge+37)));}
                Home.App app=members.get(i);
                LinearLayout cell=h.row(true);cell.setGravity(Gravity.CENTER);
                boolean selected=multiple&&chosen.contains(app.id);
                int mark=draft.pins.contains(app.id)?OrganizerUI.HOME:draft.frequent.contains(app.id)?OrganizerUI.STAR:
                    draft.favorites.contains(app.id)?OrganizerUI.DOCK:draft.hidden.contains(app.id)?OrganizerUI.SHELF:0;
                String tag=multiple?(selected?"✓":""):mark==OrganizerUI.HOME?"首屏":mark==OrganizerUI.STAR?"常用":
                    mark==OrganizerUI.DOCK?"底栏":mark==OrganizerUI.SHELF?"回收":"";
                FrameLayout icon=new FrameLayout(h);
                icon.addView(h.icon(app),new FrameLayout.LayoutParams(d(edge),d(edge),Gravity.CENTER));
                if(multiple||mark!=0){
                    ImageView badge=new ImageView(h);badge.setScaleType(ImageView.ScaleType.CENTER);
                    int color=multiple?(selected?Home.BLUE:Home.WHITE):OrganizerUI.tint(mark);
                    android.graphics.drawable.GradientDrawable badgeBg=h.box(color,12);
                    badgeBg.setStroke(d(2),multiple&&!selected?0xffc5c5cb:Home.WHITE);badge.setBackground(badgeBg);
                    if(!multiple||selected)badge.setImageDrawable(OrganizerUI.symbol(h,selected?OrganizerUI.CHECK:mark,Home.WHITE,14));
                    icon.addView(badge,new FrameLayout.LayoutParams(d(22),d(22),Gravity.END|Gravity.BOTTOM));
                }
                cell.addView(icon,d(edge+15),d(edge+10));
                TextView name=text(app.name,12,Home.INK,false);name.setGravity(Gravity.CENTER);
                name.setPadding(d(2),0,d(2),0);
                cell.addView(name,h.fill(d(20)));
                cell.setContentDescription(multiple?(selected?"已选择 ":"选择 ")+app.name:"设置 "+app.name+" "+tag);
                cell.setSelected(selected);cell.setFocusable(true);
                cell.setBackground(OrganizerUI.tap(h,selected?Home.LIGHT:0x00000000,13));
                cell.setOnClickListener(v->{
                    if(multiple){if(!chosen.add(app.id))chosen.remove(app.id);update();}
                    else inspect(app);
                });
                cell.setOnLongClickListener(v->{multiple=true;chosen.add(app.id);update();return true;});
                line.addView(cell,h.share(-1));
            }
            int rest=(Layout.COLUMNS-members.size()%Layout.COLUMNS)%Layout.COLUMNS;
            for(int i=0;i<rest;i++)line.addView(new Space(h),h.share(-1));
        }
        if(groups.isEmpty()){
            String message=!q.isEmpty()?"没有匹配的应用":filter==PENDING?"已处理全部待分类应用":filter==4?"回收区为空":filter==3?"底栏为空":
                filter==1?"还没有标记首屏应用":filter==2?"还没有标记常用应用":"暂无应用";
            TextView empty=text(message,16,Home.MUTED,false);empty.setGravity(Gravity.CENTER);
            list.addView(empty,h.fill(d(86)));
            if(!q.isEmpty()||filter!=0)list.addView(OrganizerUI.link(h,!q.isEmpty()?"清空搜索内容":"查看全部应用",false,()->{
                if(!q.isEmpty())search.setText("");else{filter=0;update();scrollToSearch();}
            }),-2,d(44));
        }
    }
    private void toggleSelection(){multiple=!multiple;chosen.clear();update();}
    private void next(){
        if(multiple){
            if(chosen.isEmpty()){h.toast("请先选择应用");return;}
            showOptions(new LinkedHashSet<>(chosen));return;
        }
        startPreview();
    }
    void inspect(Home.App app){
        if(app!=null&&!multiple)showOptions(Collections.singleton(app.id));
    }
    void dismissSheet(){
        if(sheet!=null){sheet.dismiss();sheet=null;}
    }
    private void showOptions(Set<String> ids){
        hideInput();dismissSheet();
        final Layout itemDraft=draft.copy();
        Home.App app=h.apps.get(ids.iterator().next());
        boolean single=ids.size()==1;
        Panels.Sheet panel=new Panels.Sheet(h,single?"应用设置":"批量设置");
        panel.cancel.setVisibility(VISIBLE);panel.cancel.setOnClickListener(v->dismissSheet());
        panel.done.setOnClickListener(v->saveItem(itemDraft,ids));
        LinearLayout header=h.row(false);header.setPadding(d(12),0,d(10),0);
        if(single){
            header.addView(h.icon(app),d(51),d(51));space(header,13);
            LinearLayout detailsBox=h.row(true);
            detailsBox.addView(text(app.name,18,Home.INK,true),h.fill(d(28)));
            int n=data.launches.getOrDefault(app.id,0);
            String info="从本桌面打开 "+n+" 次";
            if(app.tone.band<Palette.NAMES.length)info+="  ·  主色 "+Palette.NAMES[app.tone.band];
            detailsBox.addView(text(info,13,Home.MUTED,false),h.fill(d(23)));
            header.addView(detailsBox,h.share(-2));
        }else{
            for(String id:ids){
                if(header.getChildCount()>=3)break;
                LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(d(36),d(36));
                if(header.getChildCount()!=0)lp.leftMargin=-d(6);
                header.addView(h.icon(h.apps.get(id)),lp);
            }
            space(header,12);header.addView(text("已选 "+ids.size()+" 个应用",17,Home.INK,true),h.share(-1));
        }
        OrganizerUI.append(h,panel.group(),header,single?77:64,14);
        panel.section("放置位置");
        LinearLayout marks=panel.group();
        TextView note=Panels.note(h,"");note.setMinLines(2);panel.body.addView(note,h.fill(-2));
        boolean locked=ids.stream().anyMatch(itemDraft::protectedApp);
        boolean restricted=locked||draft.mode==Layout.LOCAL;
        LinearLayout properties=panel.group();
        TextView categoryButton=OrganizerUI.value(h,properties,OrganizerUI.CATEGORY,"分类","设置分类",()->{});
        TextView assign=restricted?null:OrganizerUI.value(h,properties,OrganizerUI.PAGES,"独立页","选择独立页",()->{});
        space(panel.body,14);
        TextView shelf=restricted?null:panel.action("",()->{});
        Runnable paint=new Runnable(){
            @Override public void run(){
                int active=itemDraft.pins.containsAll(ids)?0:itemDraft.frequent.containsAll(ids)?1:itemDraft.favorites.containsAll(ids)?2:-1;
                String[] choices={"首屏","常用","底栏"};
                int[] symbols={OrganizerUI.HOME,OrganizerUI.STAR,OrganizerUI.DOCK};
                marks.removeAllViews();
                for(int pos=0;pos<choices.length;pos++){
                    int i=pos;
                    LinearLayout row=OrganizerUI.field(h,symbols[i],choices[i]);
                    row.setSelected(i==active);row.setContentDescription(choices[i]);row.setFocusable(true);
                    row.setBackground(OrganizerUI.tap(h,0x00000000,0));
                    row.addView(new Space(h),h.share(1));
                    if(i==active){
                        ImageView check=new ImageView(h);check.setImageDrawable(OrganizerUI.symbol(h,OrganizerUI.CHECK,Home.BLUE,22));
                        row.addView(check,d(22),d(22));
                    }
                    row.setOnClickListener(v->{
                        if(restricted){h.toast(locked?"该页已保留，暂不能调整位置":"保留页面模式只调整分类");return;}
                        if(i==0&&(itemDraft.keepHome||itemDraft.frozen(0))){h.toast("请先解除首屏保留或锁定");return;}
                        int next=active==i?-1:i;
                        Set<String> union=new HashSet<>(ids);
                        if(next==0){union.addAll(itemDraft.pins);if(union.size()>h.capacity()){h.toast("首屏最多 "+h.capacity()+" 个应用");return;}}
                        if(next==2){union.addAll(itemDraft.favorites);if(itemDraft.dockTiles(union).size()>Layout.LIMIT){h.toast("底栏最多 4 个位置，请先移出一个应用或文件夹");return;}}
                        itemDraft.pins.removeAll(ids);itemDraft.frequent.removeAll(ids);itemDraft.favorites.removeAll(ids);
                        if(next>=0)itemDraft.hidden.removeAll(ids);
                        if(next==0)itemDraft.pins.addAll(ids);
                        if(next==1)itemDraft.frequent.addAll(ids);
                        if(next==2)itemDraft.favorites.addAll(ids);
                        run();
                    });
                    OrganizerUI.append(h,marks,row,49,51);
                }
                note.setText(active==0?"固定在第一屏，按标记顺序排列。再次轻点可取消。":
                        active==1?"优先放在分类文件夹旁边，方便直接打开。再次轻点可取消。":
                        active==2?"每一屏都能从底栏打开。再次轻点可取消。":"不指定位置时，应用会跟随分类排列。");
                String label=single?itemDraft.category(app.id,details,h.broad):"选择分类";
                if(!single){
                    Set<String> cats=new LinkedHashSet<>();
                    for(String id:ids)cats.add(itemDraft.category(id,details,h.broad));
                    if(cats.size()==1)label=cats.iterator().next();
                }
                String source=itemDraft.manual.containsKey(app.id)?"手动":app.autoSource;
                categoryButton.setText(single?label+" · "+source:label);
                OrganizerUI.fit(categoryButton,12,15);
                if(restricted){
                    marks.setAlpha(.5f);
                    note.setText(locked?"该页已保留，解除保留后可调整位置。":"保留页面模式只在原屏内按分类排序。");
                }else{
                    Layout.Scene scene=single?itemDraft.membership(h.apps.keySet(),details,h.broad).get(app.id):null;
                    assign.setText(scene==null?"选择或新建":scene.name);
                    boolean hidden=itemDraft.hidden.containsAll(ids);
                    shelf.setText(hidden?"移回桌面":"移入回收区  ·  不卸载");
                    shelf.setTextColor(hidden?Home.BLUE:OrganizerUI.RED);
                }
            }
        };
        paint.run();
        ((View)categoryButton.getParent()).setOnClickListener(v->chooseCategory(ids,itemDraft,paint));
        if(!restricted){
            ((View)assign.getParent()).setOnClickListener(v->new ScenePanel(h,itemDraft,()->{}).place(ids,paint));
            shelf.setOnClickListener(v->{
                if(itemDraft.hidden.containsAll(ids))itemDraft.hidden.removeAll(ids);
                else{
                    itemDraft.pins.removeAll(ids);itemDraft.frequent.removeAll(ids);itemDraft.favorites.removeAll(ids);
                    itemDraft.hidden.addAll(ids);
                }
                paint.run();
            });
        }
        if(single){
            if(preview==null&&!multiple&&!locked)AppActions.systemOptions(h,panel,app);
            Board.Tile folder=preview==null?null:proposed.find(app.id);
            if(folder!=null&&proposed.width(folder)>1&&!proposed.locked.contains(proposed.pageOf(folder))){
                panel.action("换到夹外",()->{
                    String[] names=folder.direct.stream().map(id->h.apps.get(id).name).toArray(String[]::new);
                    Panels.choose(h,"与哪个直达应用交换？",names,-1,index->{
                        dismissSheet();swap(folder,app.id,index);
                    });
                });
            }
        }else if(!restricted){
            panel.action("合并到底栏文件夹  ·  "+ids.size()+" 项",()->Panels.input(h,"新建底栏文件夹","","输入文件夹名称",12,false,name->{
                if(!itemDraft.dockFolder(name,ids)){h.toast("底栏最多放四项，请先移出一项");return;}
                saveItem(itemDraft,ids);h.toast("已加入底栏，在预览中查看");
            }));
            panel.action("新建文件夹  ·  "+ids.size()+" 项",()->Panels.input(h,"新建文件夹","","输入文件夹名称",12,false,name->{
                itemDraft.hidden.removeAll(ids);itemDraft.pins.removeAll(ids);itemDraft.frequent.removeAll(ids);itemDraft.favorites.removeAll(ids);
                for(Layout.Scene scene:itemDraft.scenes)for(String id:ids)itemDraft.assign(scene,id,false);
                itemDraft.setRule(name,0,ids,Collections.emptyList());
                if(!itemDraft.grouped()){itemDraft.mode=Layout.CATEGORY;itemDraft.packing=Layout.ROWS;}
                saveItem(itemDraft,ids);h.toast("已新增文件夹，在预览中查看");
            }));
        }
        sheet=panel.open();
    }
    private void saveItem(Layout work,Set<String> ids){
        if(!h.apps.keySet().containsAll(ids)){dismissSheet();h.toast("应用列表已变化，请重新设置");return;}
        dismissSheet();multiple=false;chosen.clear();
        modify(()->restoreDraft(work.snapshot()));
        if(filter==PENDING&&preview==null)scrollToSearch();
    }
    private void chooseCategory(Set<String> ids,Layout work,Runnable paint){
        LinkedHashSet<String> all=new LinkedHashSet<>();
        if(draft.compact)all.addAll(h.broad.values());else all.addAll(h.categories);
        all.addAll(work.custom);all.addAll(work.manual.values());
        List<String> names=new ArrayList<>(all);names.add(0,"＋ 自定义分类");names.add(0,"恢复自动分类");
        int active=ids.size()==1?names.indexOf(work.manual.get(ids.iterator().next())):-1;
        Panels.choose(h,"选择分类",names.toArray(new String[0]),active,n->{
            if(n!=1){work.move(ids,n==0?null:names.get(n));paint.run();return;}
            Panels.input(h,"自定义分类","","输入分类名称",12,false,s->{
                if(!h.categories.contains(s)&&!h.broad.containsValue(s))work.custom.add(s);
                work.move(ids,s);paint.run();
            });
        });
    }
    private void hideInput(){h.hideKeyboard(search);editor.requestFocus();}
    private void restoreDraft(String snapshot){
        try{draft.restore(snapshot);}catch(JSONException e){throw new IllegalStateException(e);}
    }
    private void modify(Runnable modification){
        if(comparing)return;
        if(preview==null){modification.run();update();return;}
        Change before=mark();
        modification.run();
        if(!reflow(false)){restoreDraft(before.layout);return;}
        remember(before);
    }
    private Change mark(){
        Change change=new Change();change.layout=draft.snapshot();change.board=proposed.copy();
        change.page=preview.page();change.tighter=tighter;change.packing=previewPacking;change.folded=folded;return change;
    }
    private void remember(Change before){
        if(before.layout.equals(draft.snapshot())&&before.board.fingerprint().equals(proposed.fingerprint()))return;
        if(undo.size()>=20)undo.removeFirst();undo.addLast(before);redo.clear();footer();
    }
    private void step(Deque<Change> from,Deque<Change> to){
        if(from.isEmpty()||comparing)return;
        to.addLast(mark());Change c=from.removeLast();restoreDraft(c.layout);
        proposed=c.board;tighter=c.tighter;previewPacking=c.packing;folded=c.folded;preview.show(proposed,c.page);footer();
    }
    private void startPreview(){
        hideInput();
        boolean resume=paused!=null&&draft.snapshot().equals(paused.layout)&&paused.board.complete(h.apps.keySet());
        if(resume){
            proposed=paused.board.copy();tighter=paused.tighter;previewPacking=paused.packing;folded=paused.folded;
        }else{
            if(!reflow(true))return;
            undo.clear();redo.clear();
        }
        int landingPage=resume?paused.page:landing();
        paused=null;comparing=false;
        editor.setVisibility(GONE);h.chrome(false);
        LinearLayout frame=h.row(true);preview=new Workspace(h,true);
        frame.addView(preview,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout footer=h.row(true);footer.setBackgroundColor(Home.GROUPED);
        footer.setPadding(d(13),d(2),d(13),d(10));
        summary=text("",12,Home.MUTED,false);summary.setGravity(Gravity.CENTER);
        footer.addView(summary,h.fill(d(27)));
        previewStyles=h.row(false);footer.addView(previewStyles,h.fill(d(34)));space(footer,6);
        LinearLayout line=h.row(false);
        TextView edit=OrganizerUI.link(h,"继续调整",false,this::edit);
        OrganizerUI.fit(edit,13,16);line.addView(edit,h.share(d(44)));
        undoButton=OrganizerUI.iconButton(h,"撤销",OrganizerUI.UNDO,22,()->step(undo,redo));
        redoButton=OrganizerUI.iconButton(h,"重做",OrganizerUI.REDO,22,()->step(redo,undo));
        line.addView(undoButton,d(44),d(44));line.addView(redoButton,d(44),d(44));space(line,8);
        applyButton=OrganizerUI.primary(h,"应用布局",this::applyPlan);
        OrganizerUI.fit(applyButton,13,16);line.addView(applyButton,h.share(d(44)));
        footer.addView(line,h.fill(-2));frame.addView(footer,h.fill(-2));
        addView(frame);preview.show(proposed,landingPage);footer();
    }
    private int landing(){
        if(draft.mode==Layout.COLOR&&!draft.keepHome&&!draft.frozen(0))return 0;
        return Math.min(1,proposed.pages.size()-1);
    }
    private boolean reflow(boolean jump){
        try{
            Arrangement.Result result=Arrangement.plan(draft,details,h.broad,h.capacity(),data);
            if(draft.exceeds(result.board)){limitConflict(result.board);return false;}
            proposed=result.board;tighter=result.tighter;previewPacking=result.packing;folded=result.folded;
            if(preview!=null){
                int p=jump?landing():preview.page();
                preview.show(proposed,p);footer();
            }
            return true;
        }catch(IllegalArgumentException bad){h.toast(bad.getMessage());return false;}
    }
    private void retry(Layout choice){
        // A failed change inside a preview is rolled back. Only an explicit
        // choice in the conflict sheet can replace that last valid preview.
        modify(()->restoreDraft(choice.snapshot()));
        if(preview==null)startPreview();
    }
    private void limitConflict(Board b){
        Layout requested=draft.copy();
        Panels.Sheet notice=new Panels.Sheet(h,"最多 "+requested.target+" 屏放不下");
        notice.done.setText("返回");
        String reason;
        boolean byColor=requested.mode==Layout.COLOR;
        boolean flat=byColor?!requested.colorFolders:requested.packing==Layout.FLAT;
        boolean fixed=requested.keepHome||requested.frozen(0);
        int system=0;
        for(List<Board.Tile> page:b.pages)for(Board.Tile tile:page)
            if(!tile.folder()&&Layout.systemCategory(requested.detail(tile.id(),details)))system++;
        if(!b.locked.isEmpty()&&b.locked.last()>=requested.target)
            reason="第 "+(b.locked.last()+1)+" 屏已锁定。请先解锁该页，或提高屏数上限。";
        else if(fixed&&requested.target==1)
            reason="首屏"+(requested.frozen(0)?"已锁定":"保留原布局")+"，无法再放入其他页面的应用。";
        else if(!requested.membership(details.keySet(),details,h.broad).isEmpty())
            reason="独立页需要单独占屏。可在「独立页」中移除专页，应用会回到分类布局。";
        else if(flat)
            reason="全部平铺时，每屏最多放 "+b.capacity+" 个图标。改用文件夹可以节省位置。";
        else if(requested.pins.size()>=b.capacity&&requested.target==1)
            reason="手动标记的首屏应用已占满 "+b.capacity+" 个位置。请减少首屏标记。";
        else if(!byColor&&system>1&&requested.systemLimit<Layout.SYSTEM.length)
            reason="有 "+system+" 个系统应用单独放置。可提高系统夹上限，或减少需要单独显示的应用。";
        else if(!b.locked.isEmpty()||fixed)
            reason="锁定页和保留的首屏不能加入其他应用。请解除保留或锁定后重试。";
        else if(byColor)
            reason="每个同色文件夹最多放 9 个应用，不同颜色分开收纳。可改用分区整理。";
        else reason="请减少首屏或常用标记、合并分类，或放宽屏数上限。";
        notice.text("按当前规则排出 "+b.pages.size()+" 屏。"+reason+"桌面未更改。");
        if(!fixed&&b.locked.isEmpty()){
            // Offer only alternatives that really fit the requested number of screens.
            Layout option=requested.copy();
            if(flat){
                if(byColor)option.colorFolders=true;else option.packing=Layout.FOLDERS;
                offerIfFits(notice,option,byColor?"改用同色入夹并预览":"改用同类放入夹并预览");
            }else if(!byColor&&requested.scenes.isEmpty()){
                boolean offered=false;
                if(!requested.compact){
                    option.compact=true;
                    offered=offerIfFits(notice,option,"改用精简分类并预览");
                }
                if(!offered&&system>1){
                    for(int n=requested.systemLimit+1;n<=Layout.SYSTEM.length;n++){
                        Layout grouped=requested.copy();grouped.systemLimit=n;
                        if(offerIfFits(notice,grouped,"系统夹上限改为 "+n+" 个并预览"))break;
                    }
                }
            }
        }
        int count=b.pages.size();
        notice.action(count<=15?"改为最多 "+count+" 屏并预览":"改为自动紧凑并预览",()->{
            notice.close();requested.target=count<=15?count:0;retry(requested);
        });
        notice.action("调整整理设置",()->{
            notice.close();
            if(preview!=null)edit();
            restoreDraft(requested.snapshot());update();
            new PlanSettings(h,draft,original,this::update).open();
        });
        notice.open();
    }
    private boolean offerIfFits(Panels.Sheet notice,Layout option,String label){
        try{
            if(option.exceeds(Arrangement.plan(option,details,h.broad,h.capacity(),data).board))return false;
        }catch(IllegalArgumentException impossible){return false;}
        notice.action(label,()->{notice.close();retry(option);});
        return true;
    }
    private void enabled(View button,boolean enabled){
        button.setEnabled(enabled);button.setAlpha(enabled?1:.4f);
    }
    private void footer(){
        if(preview==null)return;
        preview.previewLimit(draft.mode==Layout.LOCAL?0:draft.target);
        enabled(undoButton,!comparing&&!undo.isEmpty());enabled(redoButton,!comparing&&!redo.isEmpty());
        enabled(applyButton,!comparing&&!draft.exceeds(proposed));
        previewStyles.setVisibility(comparing||draft.mode==Layout.LOCAL?GONE:VISIBLE);
        if(!comparing)styleSelector(previewStyles);
        int count=proposed.pages.size();
        String info=original.pages.size()+" → "+count+" 屏";
        int loose=0;
        List<Board.Tile> first=proposed.pages.get(0);
        for(int i=0;i<first.size();){
            Board.Tile t=first.get(i);
            if(!t.folder())loose++;
            i+=proposed.width(t);
        }
        if(tighter&&!draft.keepHome&&!draft.frozen(0)&&draft.mode!=Layout.COLOR&&loose!=draft.homeSize)
            info+="  ·  首屏散放 "+loose+" 个";
        if(previewPacking!=draft.packing)info+="  ·  改用同类入夹";
        else if(folded>0)info+="  ·  收起 "+folded+" 组直达";
        else if(tighter)info+="  ·  已按上限排列";
        else if(!proposed.shelf.isEmpty())info+="  ·  回收区 "+proposed.shelf.size()+" 项";
        else info+="  ·  长按可拖动，轻点可设置";
        summary.setText(comparing?"正在查看原布局，点上方返回继续预览":info);
        OrganizerUI.fit(summary,10,12);
    }
    void compare(){
        if(preview==null)return;
        comparing=!comparing;preview.original(comparing);
        preview.show(comparing?original:proposed,preview.page());footer();
    }
    void pages(){
        if(preview==null)return;
        final boolean readOnly=comparing;
        new PagePanel(h,readOnly?"原布局":"页面总览",readOnly?original:proposed,preview.page(),!readOnly,(b,p)->{
            if(preview==null||!b.complete(h.apps.keySet()))return;
            if(!readOnly&&!b.fingerprint().equals(proposed.fingerprint()))previewEdited(b,p);
            preview.show(readOnly?original:proposed,p);
        }).open();
    }
    void previewEdited(Board changed,int page){
        if(preview==null||comparing||!changed.complete(h.apps.keySet()))return;
        if(draft.exceeds(changed)){
            preview.show(proposed,page);h.toast("已达 "+draft.target+" 屏上限，请先调整屏幕数量");return;
        }
        Change before=mark();
        draft.keepFolderEdits(proposed,changed);
        proposed=changed;draft.accept(proposed.copy());draft.syncRules();remember(before);
    }
    private void swap(Board.Tile folder,String id,int position){
        if(preview==null||comparing)return;
        Change before=mark();
        if(proposed.swapDirect(folder,id,position)){
            List<String> keys=new ArrayList<>(folder.ids);keys.addAll(folder.direct);
            draft.setRule(folder.name,folder.direct.size(),keys,folder.direct);
            draft.accept(proposed.copy());
            preview.show(proposed,proposed.pageOf(folder));remember(before);
        }
    }
    void folderRule(Board.Tile display){
        if(preview==null||comparing||display==null)return;
        Board.Tile folder=proposed.find(display.id());
        if(folder==null||!folder.folder())return;
        if(proposed.locked.contains(proposed.pageOf(folder))||draft.keepHome&&proposed.pageOf(folder)==0){
            h.toast("请先取消页面锁定或首屏保留");return;
        }
        if(!draft.grouped()){h.toast("请先选择左夹右三、双类并排或按常用混排");return;}
        Layout.Rule current=draft.ruleFor(folder.ids);
        Set<String> keys=new LinkedHashSet<>(folder.ids);keys.addAll(folder.direct);
        if(current!=null)keys.addAll(current.keys);
        int selected=current==null?0:current.outside+1;
        String[] labels={"跟随全局","普通文件夹","左夹右一","左夹右二","左夹右三"};
        for(int i=2;i<labels.length;i++)if(i+1>keys.size())labels[i]+="  ·  还差 "+(i+1-keys.size())+" 个";
        Panels.choose(h,folder.name+" · 文件夹排布",labels,selected,n->{
            if(n==selected)return;
            if(n>1&&n+1>keys.size()){h.toast("夹内至少保留两个应用");return;}
            modify(()->draft.setRule(folder.name,n-1,keys,folder.direct));
            Board.Tile moved=proposed.find(folder.id());
            if(moved!=null)preview.show(proposed,proposed.pageOf(moved));
        });
    }
    private void edit(){
        paused=mark();
        removeViewAt(1);preview=null;previewStyles=null;proposed=null;
        comparing=false;
        editor.setVisibility(VISIBLE);editor.requestFocus();h.chrome(true);update();
    }
    private void applyPlan(){
        if(proposed==null||comparing)return;
        if(draft.exceeds(proposed)){limitConflict(proposed);return;}
        draft.accept(proposed.copy());draft.syncRules();
        if(h.save(draft,0))h.toast("已应用 "+proposed.pages.size()+" 屏，可在整理菜单撤销");
    }
    void back(){
        if(preview!=null){
            if(!preview.closeFolder()){if(comparing)compare();else edit();}
            return;
        }
        if(multiple){toggleSelection();return;}
        hideInput();h.resumeEdit();
    }
}
