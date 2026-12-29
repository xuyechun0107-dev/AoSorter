package com.aosorter.home;

import android.app.Dialog;
import android.graphics.*;
import android.graphics.drawable.ColorDrawable;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;

/** Local search is available from ordinary home screens only. No history or network requests. */
final class Finder {
    private final Home h;
    private final Dialog window;
    private final EditText input;
    private final LinearLayout results;
    private Home.App first;
    static void show(Home h){new Finder(h).open();}

    static View pill(Home h){
        LinearLayout bar=h.row(false);bar.setGravity(Gravity.CENTER);bar.setBackground(new Glass(h,Glass.SEARCH));
        View glass=new View(h){
            final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(Canvas c){
                float w=getWidth();paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(w*.112f);
                paint.setColor(0xdfffffff);paint.setStrokeCap(Paint.Cap.ROUND);
                c.drawCircle(.42f*w,.42f*w,.29f*w,paint);c.drawLine(.64f*w,.64f*w,.88f*w,.88f*w,paint);
            }
        };
        bar.addView(glass,h.dp(12),h.dp(12));h.space(bar,4);
        TextView name=h.label("搜索",12,0xeaffffff,false);name.setGravity(Gravity.CENTER);bar.addView(name,-2,-1);
        bar.setContentDescription("搜索应用");bar.setOnClickListener(v->show(h));
        return bar;
    }
    private Finder(Home host){
        h=host;window=h.track(new Dialog(h));
        window.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout root=h.row(true);root.setBackground(h.box(0xf4f3f8f6,26));
        root.setPadding(h.dp(14),h.dp(14),h.dp(14),h.dp(12));
        LinearLayout head=h.row(false);root.addView(head,h.fill(h.dp(46)));
        input=new EditText(h);input.setHint("搜索应用、分类或文件夹");input.setSingleLine();
        input.setTextSize(15);input.setTextColor(Home.INK);input.setHintTextColor(Home.MUTED);
        input.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        input.setBackground(h.box(Home.WHITE,18));input.setPadding(h.dp(12),0,h.dp(8),0);
        head.addView(input,h.share(-1));h.space(head,6);
        head.addView(h.button("取消",false,window::dismiss),-2,h.dp(42));h.space(root,10);
        ScrollView scroller=new ScrollView(h);results=h.row(true);scroller.addView(results);
        root.addView(scroller,new LinearLayout.LayoutParams(-1,0,1));
        input.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(Editable query){scroller.scrollTo(0,0);populate();}
        });
        input.setOnEditorActionListener((v,id,key)->{
            if(id==EditorInfo.IME_ACTION_SEARCH&&first!=null){launch(first);return true;}
            return false;
        });
        window.setContentView(root);window.setCanceledOnTouchOutside(true);
        Window w=window.getWindow();w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        w.setDimAmount(.35f);w.setGravity(Gravity.TOP);
        WindowManager.LayoutParams lp=w.getAttributes();lp.y=h.dp(22);w.setAttributes(lp);
        w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE|WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
    }
    private void launch(Home.App app){
        if(!h.apps.containsKey(app.id)||h.layout.hidden.contains(app.id))return;
        window.dismiss();h.launch(app);
    }
    private void populate(){
        String needle=input.getText().toString().trim().toLowerCase(Locale.ROOT);
        first=null;results.removeAllViews();
        Map<String,String> details=h.details();Board b=h.layout.board;
        for(Home.App app:h.apps.values()){
            if(b.shelf.contains(app.id))continue;
            Board.Tile tile=b.find(app.id);
            boolean bottom=tile==null;
            if(bottom)tile=b.inDock(app.id);
            if(tile==null)continue;
            String folder=tile.folder()?tile.name:"";
            String category=h.layout.category(app.id,details,h.broad);
            if(!(app.name+" "+folder+" "+category+" "+app.auto+" "+app.target.getPackageName()).toLowerCase(Locale.ROOT).contains(needle))continue;
            if(first==null)first=app;
            LinearLayout row=h.row(false);row.setPadding(h.dp(6),0,h.dp(6),0);
            row.addView(h.icon(app),h.dp(42),h.dp(42));h.space(row,12);
            LinearLayout text=h.row(true);
            text.addView(h.label(app.name,16,Home.INK,true),h.fill(h.dp(26)));
            String place=bottom?"底栏":"第 "+(b.pageOf(tile)+1)+" 屏";
            text.addView(h.label(place+"  ·  "+(folder.isEmpty()?category:folder),12,Home.MUTED,false),h.fill(h.dp(18)));
            row.addView(text,h.share(-2));row.setContentDescription("打开 "+app.name);
            row.setOnClickListener(v->launch(app));results.addView(row,h.fill(h.dp(62)));
        }
        if(first==null)results.addView(Panels.note(h,"未找到匹配应用。已隐藏的应用可从整理页的回收区移回。"));
    }
    private void open(){
        populate();h.applyNavigation(window.getWindow());window.show();
        window.getWindow().setLayout(Math.min(h.dp(520),h.getResources().getDisplayMetrics().widthPixels-h.dp(24)),
            Math.min(h.dp(435),Math.round(h.getResources().getDisplayMetrics().heightPixels*.55f)));
        input.requestFocus();
    }
}
