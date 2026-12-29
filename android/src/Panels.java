package com.aosorter.home;

import android.app.*;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.text.InputFilter;
import android.view.*;
import android.widget.*;
import java.util.function.*;

final class Panels {
    static TextView note(Home h,String msg){
        TextView text=h.label(msg,13,Home.MUTED,false);
        text.setSingleLine(false);text.setLineSpacing(h.dp(2),1);
        text.setPadding(h.dp(10),h.dp(6),h.dp(10),h.dp(9));return text;
    }
    static TextView action(Home h,String title,Runnable click){
        TextView b=OrganizerUI.link(h,title,false,click);
        b.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
        b.setPadding(h.dp(14),0,h.dp(14),0);return b;
    }
    static final class Sheet {
        final Home h;
        final LinearLayout root,body;
        final TextView label,done,cancel;
        final ScrollView scroll;
        private Dialog dialog;
        private LinearLayout lastGroup;
        private float from;
        int reservedTopDp=54;
        Sheet(Home h,String title){
            this.h=h;
            root=new LinearLayout(h){
                @Override protected void onMeasure(int w,int height){
                    int cap=h.getResources().getDisplayMetrics().heightPixels-h.dp(reservedTopDp);
                    if(MeasureSpec.getSize(height)>cap)height=MeasureSpec.makeMeasureSpec(cap,MeasureSpec.AT_MOST);
                    super.onMeasure(w,height);
                }
            };
            root.setOrientation(LinearLayout.VERTICAL);root.setGravity(Gravity.CENTER_HORIZONTAL);
            root.setPadding(h.dp(16),h.dp(6),h.dp(16),h.dp(14));
            android.graphics.drawable.GradientDrawable background=h.box(Home.GROUPED,0);
            float r=h.dp(24);
            background.setCornerRadii(new float[]{r,r,r,r,0,0,0,0});root.setBackground(background);
            LinearLayout handle=h.row(true);
            View bar=new View(h);bar.setBackground(h.box(0xffc5c5cb,3));
            handle.addView(bar,h.dp(37),h.dp(5));h.space(handle,3);
            LinearLayout top=h.row(false);
            cancel=OrganizerUI.link(h,"取消",false,this::close);
            cancel.setVisibility(View.INVISIBLE);cancel.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
            top.addView(cancel,h.dp(54),h.dp(44));
            label=h.label(title,17,Home.INK,true);label.setGravity(Gravity.CENTER);
            OrganizerUI.fit(label,13,17);top.addView(label,h.share(-1));
            done=OrganizerUI.link(h,"完成",true,this::close);done.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
            top.addView(done,h.dp(54),h.dp(44));handle.addView(top,h.fill(h.dp(44)));
            handle.setOnTouchListener((v,e)->{
                switch(e.getActionMasked()){
                    case MotionEvent.ACTION_DOWN:root.animate().cancel();from=e.getRawY()-root.getTranslationY();return true;
                    case MotionEvent.ACTION_MOVE:root.setTranslationY(Math.max(0,e.getRawY()-from));return true;
                    case MotionEvent.ACTION_UP:
                        if(root.getTranslationY()>Math.min(h.dp(76),root.getHeight()*.28f)){close();return true;}
                        break;
                    case MotionEvent.ACTION_CANCEL:break;
                    default:return true;
                }
                root.animate().translationY(0).setDuration(160).start();return true;
            });
            root.addView(handle,h.fill(-2));h.space(root,4);
            scroll=new ScrollView(h);scroll.setVerticalScrollBarEnabled(false);
            body=h.row(true);scroll.addView(body,new ScrollView.LayoutParams(-1,-2));
            root.addView(scroll,new LinearLayout.LayoutParams(-1,-2,1));
        }
        Dialog open(){return open(.34f,null);}
        Dialog open(float dimAmount,Runnable dismissed){
            dialog=h.track(new Dialog(h),dismissed);dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
            dialog.setContentView(root);
            Window w=dialog.getWindow();w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            w.setDimAmount(dimAmount);w.setGravity(Gravity.BOTTOM);w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
            // Even a zero-strength dim layer can force white status icons over the light editor.
            if(dimAmount==0f)w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            h.applyNavigation(w);
            dialog.setCanceledOnTouchOutside(true);dialog.show();
            w.setLayout(Math.min(h.dp(560),h.getResources().getDisplayMetrics().widthPixels),-2);
            return dialog;
        }
        void close(){if(dialog!=null)dialog.dismiss();}
        void text(String msg){body.addView(note(h,msg),h.fill(-2));}
        void section(String title){
            TextView text=h.label(title,14,Home.MUTED,false);text.setPadding(h.dp(11),h.dp(5),0,0);
            body.addView(text,h.fill(h.dp(36)));
        }
        LinearLayout group(){
            if(lastGroup==null||lastGroup.getParent()!=body||body.getChildAt(body.getChildCount()-1)!=lastGroup){
                lastGroup=OrganizerUI.group(h);body.addView(lastGroup,h.fill(-2));
            }
            return lastGroup;
        }
        TextView action(String title,Runnable click){
            TextView row=Panels.action(h,title,click);
            OrganizerUI.append(h,group(),row,49,14);return row;
        }
        void option(String title,String value,Runnable click){
            TextView label=OrganizerUI.value(h,group(),0,title,title+" "+value,click);
            label.setText(value);
        }
    }
    static void choose(Home h,String title,String[] options,int selected,IntConsumer chosen){
        Sheet menu=new Sheet(h,title);menu.done.setText("取消");
        for(int i=0;i<options.length;i++){
            int n=i;
            TextView row=menu.action(options[n],()->{menu.close();chosen.accept(n);});
            boolean current=selected==i;
            row.setTextColor(Home.INK);row.setSelected(current);
            if(current)row.setCompoundDrawablesWithIntrinsicBounds(null,null,OrganizerUI.symbol(h,OrganizerUI.CHECK,Home.BLUE,22),null);
        }
        menu.open();
        if(selected>0&&selected<options.length)menu.scroll.post(()->{
            View item=menu.group().getChildAt(selected*2);
            if(item!=null)menu.scroll.scrollTo(0,Math.max(0,item.getTop()-(menu.scroll.getHeight()-item.getHeight())/2));
        });
    }
    static void input(Home h,String title,String value,String hint,int length,boolean optional,Consumer<String> save){
        Sheet panel=new Sheet(h,title);
        panel.cancel.setVisibility(View.VISIBLE);panel.done.setText("确定");
        EditText input=new EditText(h);input.setHint(hint);input.setText(value);input.setSingleLine();
        input.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_DONE);
        input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(length)});input.setSelectAllOnFocus(true);
        input.setBackground(h.box(Home.WHITE,13));input.setTextSize(17);input.setTextColor(Home.INK);
        input.setHintTextColor(Home.MUTED);input.setPadding(h.dp(14),0,h.dp(14),0);
        panel.body.addView(input,h.fill(h.dp(50)));
        panel.done.setOnClickListener(v->{
            String s=input.getText().toString().trim();
            if(s.isEmpty()&&!optional){input.setError("请输入名称");return;}
            h.hideKeyboard(input);panel.close();save.accept(s);
        });
        input.setOnEditorActionListener((v,action,event)->{
            if(action!=android.view.inputmethod.EditorInfo.IME_ACTION_DONE)return false;
            panel.done.performClick();return true;
        });
        Dialog dialog=panel.open();
        dialog.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE|
            WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
        input.requestFocus();
    }
    static void confirm(Home h,String title,String message,String label,Runnable yes){
        h.alert().setTitle(title).setMessage(message).setNegativeButton("取消",null)
            .setPositiveButton(label,(d,n)->yes.run()).show();
    }
    static void color(Home h,int selected,IntConsumer onSelect){
        Sheet panel=new Sheet(h,"起始颜色");
        panel.action((selected<0?"✓  ":"")+"默认渐变",()->{panel.close();onSelect.accept(-1);});
        LinearLayout line=null;
        for(int i=0;i<Palette.NAMES.length;i++){
            final int index=i;
            if(i%3==0){line=h.row(false);panel.body.addView(line,h.fill(h.dp(64)));}
            else h.space(line,5);
            TextView item=h.button((selected==i?"✓ ":"")+Palette.NAMES[i],selected==i,()->{panel.close();onSelect.accept(index);});
            item.setPadding(h.dp(6),0,h.dp(6),0);
            android.graphics.drawable.GradientDrawable dot=h.box(Palette.SWATCH[i],11);
            dot.setStroke(h.dp(1),0x33000000);dot.setBounds(0,0,h.dp(18),h.dp(18));
            item.setCompoundDrawables(dot,null,null,null);item.setCompoundDrawablePadding(h.dp(1));
            line.addView(item,h.share(h.dp(50)));
        }
        panel.open();
    }
}
