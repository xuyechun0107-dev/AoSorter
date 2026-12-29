package com.aosorter.home;

import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.*;
import android.text.*;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.util.function.IntConsumer;

/** Native Android controls shared by the organizer, its sheets and the preview. */
final class OrganizerUI {
    private OrganizerUI(){}
    static final int SECONDARY=0xff686870, TRACK=0xffe5e5ea, LINE=0xffd9d9df, RED=0xffcf2d2a;
    static final int CATEGORY=1, ARRANGE=2, SLIDERS=3, PAGES=4, HOME=5, STAR=6, DOCK=7,
        NEXT=8, BACK=9, MORE=10, FIND=11, CLEAR=12, CHECK=13, DOWN=14, UNDO=15, REDO=16, SHELF=17;

    /** Use density-independent geometry. Nothing here depends on an icon font or private OS assets. */
    static Drawable symbol(Home h,int kind,int color,int dp){
        return new Drawable(){
            final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
            final Path path=new Path();
            final int size=h.dp(dp);
            { p.setColor(color);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND); }
            @Override public int getIntrinsicWidth(){return size;}
            @Override public int getIntrinsicHeight(){return size;}
            private void line(Canvas c,float... xy){
                path.reset();path.moveTo(xy[0],xy[1]);
                for(int i=2;i<xy.length;i+=2)path.lineTo(xy[i],xy[i+1]);
                c.drawPath(path,p);
            }
            @Override public void draw(Canvas c){
                Rect r=getBounds();int save=c.save();
                c.translate(r.left,r.top);c.scale(r.width()/24f,r.height()/24f);
                p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(2f);
                switch(kind){
                    case CATEGORY:
                        p.setStyle(Paint.Style.FILL);
                        for(int x=3;x<=13;x+=10)for(int y=3;y<=13;y+=10)c.drawRoundRect(x,y,x+8,y+8,2.2f,2.2f,p);
                        break;
                    case ARRANGE:
                        c.drawRoundRect(2.5f,4,21.5f,20,3,3,p);
                        c.drawLine(10,4,10,20,p);c.drawLine(10,12,21.5f,12,p);break;
                    case SLIDERS:
                        for(int i=0;i<3;i++){
                            float y=5+i*7,x=i==1?16:8;
                            c.drawLine(2.5f,y,x-2.2f,y,p);c.drawLine(x+2.2f,y,21.5f,y,p);
                            c.drawCircle(x,y,2.2f,p);
                        }break;
                    case PAGES:
                        c.drawRoundRect(8,2,20,18,2.5f,2.5f,p);
                        line(c,4,6,4,19,5,21,7,22,16,22);break;
                    case HOME:
                        line(c,2,11,12,2.5f,22,11);
                        line(c,5,9,5,21,10,21,10,15,14,15,14,21,19,21,19,9);break;
                    case STAR:
                        p.setStyle(Paint.Style.FILL);path.reset();
                        for(int i=0;i<10;i++){
                            double theta=Math.PI*(i*.2-.5);float radius=i%2==0?11.5f:5.9f;
                            float x=12+radius*(float)Math.cos(theta),y=12+radius*(float)Math.sin(theta);
                            if(i==0)path.moveTo(x,y);else path.lineTo(x,y);
                        }
                        path.close();c.drawPath(path,p);break;
                    case DOCK:
                        c.drawRoundRect(1.5f,6,22.5f,18,4.5f,4.5f,p);
                        p.setStyle(Paint.Style.FILL);
                        for(int i=0;i<3;i++)c.drawCircle(6.5f+5.5f*i,12,1.7f,p);
                        break;
                    case SHELF:
                        c.drawRoundRect(2,4,22,9,1.5f,1.5f,p);
                        line(c,4,9,4,20,20,20,20,9);c.drawLine(9,13,15,13,p);break;
                    case NEXT:p.setStrokeWidth(2.8f);line(c,9,5,16,12,9,19);break;
                    case BACK:p.setStrokeWidth(2.9f);line(c,16.5f,3,7.5f,12,16.5f,21);break;
                    case MORE:
                        p.setStrokeWidth(1.8f);c.drawCircle(12,12,10,p);p.setStyle(Paint.Style.FILL);
                        for(int i=0;i<3;i++)c.drawCircle(7.5f+4.5f*i,12,1.35f,p);break;
                    case FIND:
                        p.setStrokeWidth(2.45f);c.drawCircle(10,10,7,p);c.drawLine(15.3f,15.3f,21,21,p);break;
                    case CLEAR:
                        p.setStyle(Paint.Style.FILL);c.drawCircle(12,12,10.5f,p);
                        p.setColor(Color.WHITE);p.setStyle(Paint.Style.STROKE);
                        c.drawLine(8.5f,8.5f,15.5f,15.5f,p);c.drawLine(8.5f,15.5f,15.5f,8.5f,p);
                        p.setColor(color);break;
                    case CHECK:p.setStrokeWidth(2.7f);line(c,4,12,10,18,20,6);break;
                    case DOWN:p.setStrokeWidth(2.9f);line(c,5,9,12,16,19,9);break;
                    case REDO:case UNDO:
                        if(kind==REDO)c.scale(-1,1,12,12);
                        line(c,8,4,2.5f,9.5f,8,15);
                        path.reset();path.moveTo(3,9.5f);path.lineTo(13,9.5f);
                        path.cubicTo(19,9.5f,21,13.5f,21,19);c.drawPath(path,p);break;
                }
                c.restoreToCount(save);
            }
            @Override public void setAlpha(int alpha){p.setAlpha(alpha);invalidateSelf();}
            @Override public void setColorFilter(ColorFilter filter){p.setColorFilter(filter);invalidateSelf();}
            @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
        };
    }
    static int tint(int kind){
        switch(kind){
            case HOME:case CATEGORY:return 0xff087bfa;
            case ARRANGE:return 0xff5d5ce2;
            case SLIDERS:return 0xff777781;
            case PAGES:return 0xffff9021;
            case STAR:return 0xffed9000;
            case DOCK:return 0xff159974;
            default:return 0xff7c7c85;
        }
    }
    static ImageView mark(Home h,int kind,int size){
        ImageView v=new ImageView(h);v.setScaleType(ImageView.ScaleType.CENTER);
        v.setImageDrawable(symbol(h,kind,Home.WHITE,Math.round(size*.72f)));
        v.setBackground(h.box(tint(kind),Math.round(size*.26f)));
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);return v;
    }
    static void fit(TextView v,int min,int max){
        v.setIncludeFontPadding(false);v.setHorizontallyScrolling(false);v.setMaxLines(1);
        v.setAutoSizeTextTypeUniformWithConfiguration(min,max,1,TypedValue.COMPLEX_UNIT_SP);
    }
    static RippleDrawable tap(Home h,int color,int radius){
        return new RippleDrawable(ColorStateList.valueOf(0x19091426),h.box(color,radius),h.box(Home.WHITE,radius));
    }
    static TextView link(Home h,String title,boolean bold,Runnable action){
        TextView v=h.button(title,false,action);v.setTextSize(16);
        v.setTypeface(Typeface.DEFAULT,bold?Typeface.BOLD:Typeface.NORMAL);
        v.setPadding(h.dp(3),0,h.dp(3),0);v.setBackground(tap(h,Color.TRANSPARENT,12));return v;
    }
    static ImageButton iconButton(Home h,String label,int kind,int size,Runnable action){
        ImageButton v=new ImageButton(h);v.setScaleType(ImageView.ScaleType.CENTER);v.setPadding(0,0,0,0);
        v.setImageDrawable(symbol(h,kind,Home.BLUE,size));v.setBackground(tap(h,Color.TRANSPARENT,22));
        v.setContentDescription(label);v.setOnClickListener(x->action.run());return v;
    }
    static TextView primary(Home h,String title,Runnable action){
        TextView v=h.button(title,true,action);v.setTextSize(17);v.setPadding(h.dp(8),0,h.dp(8),0);
        v.setBackground(tap(h,Home.BLUE,15));return v;
    }
    static LinearLayout group(Home h){
        LinearLayout v=h.row(true);v.setBackground(h.box(Home.WHITE,16));v.setClipToOutline(true);return v;
    }
    static boolean shortScreen(Home h){
        return h.getResources().getConfiguration().screenHeightDp<625;
    }
    static void divider(Home h,LinearLayout parent,int start){
        View v=new View(h);v.setBackgroundColor(LINE);
        LinearLayout.LayoutParams lp=h.fill(Math.max(1,h.dp(1)/2));lp.gravity=Gravity.START;lp.leftMargin=h.dp(start);
        parent.addView(v,lp);
    }
    static void append(Home h,LinearLayout group,View row,int height,int start){
        if(group.getChildCount()>0)divider(h,group,start);
        group.addView(row,h.fill(h.dp(height)));
    }
    static LinearLayout field(Home h,int kind,String title){
        LinearLayout line=h.row(false);line.setPadding(h.dp(13),0,h.dp(12),0);
        if(kind!=0){line.addView(mark(h,kind,28),h.dp(28),h.dp(28));h.space(line,10);}
        TextView name=h.label(title,16,Home.INK,false);
        line.addView(name,-2,-1);return line;
    }
    static TextView value(Home h,LinearLayout group,int kind,String title,String label,Runnable action){
        LinearLayout line=field(h,kind,title);h.space(line,8);
        TextView value=h.label("",15,SECONDARY,false);value.setGravity(Gravity.CENTER_VERTICAL|Gravity.END);
        line.addView(value,h.share(-1));h.space(line,6);
        ImageView more=new ImageView(h);more.setImageDrawable(symbol(h,NEXT,0xffa6a6ad,17));
        line.addView(more,h.dp(15),h.dp(20));
        line.setContentDescription(label);line.setBackground(tap(h,Color.TRANSPARENT,0));
        line.setFocusable(true);line.setOnClickListener(v->action.run());
        append(h,group,line,50,kind==0?14:51);
        return value;
    }
    static void quickLink(Home h,LinearLayout group,int kind,String title,String label,Runnable action){
        LinearLayout row=h.row(false);row.setPadding(h.dp(11),0,h.dp(10),0);
        row.addView(mark(h,kind,24),h.dp(24),h.dp(24));h.space(row,7);
        TextView name=h.label(title,15,Home.INK,false);
        fit(name,12,15);row.addView(name,h.share(-1));
        ImageView more=new ImageView(h);more.setImageDrawable(symbol(h,NEXT,0xffa6a6ad,16));
        row.addView(more,h.dp(14),h.dp(18));
        row.setContentDescription(label);row.setBackground(tap(h,Color.TRANSPARENT,0));
        row.setFocusable(true);row.setOnClickListener(v->action.run());
        group.addView(row,h.share(h.dp(46)));
    }

    static LinearLayout setting(Home h,LinearLayout group,int kind,String label){
        LinearLayout row=field(h,kind,label);h.space(row,12);
        LinearLayout picker=h.row(false);row.addView(picker,h.share(h.dp(34)));
        append(h,group,row,shortScreen(h)?46:52,51);return picker;
    }
    static void segments(Home h,LinearLayout parent,String[] labels,int selected,IntConsumer onSelect){
        parent.removeAllViews();
        boolean shortBar=labels.length==2;
        parent.setBackground(h.box(TRACK,10));parent.setPadding(h.dp(2),h.dp(2),h.dp(2),h.dp(2));
        for(int i=0;i<labels.length;i++){
            final int index=i;
            boolean current=selected==index;
            String label=labels[i];boolean menu=label.endsWith(" ▾");
            if(menu)label=label.substring(0,label.length()-2);
            TextView v=h.label(label,14,Home.INK,current);v.setGravity(Gravity.CENTER);
            v.setSelected(current);v.setFocusable(true);v.setOnClickListener(x->onSelect.accept(index));
            if(menu){
                v.setContentDescription(labels[i]);
                v.setCompoundDrawablesWithIntrinsicBounds(null,null,symbol(h,DOWN,Home.INK,11),null);
                v.setCompoundDrawablePadding(h.dp(1));v.setPadding(h.dp(2),0,h.dp(2),0);
            }
            fit(v,10,shortBar?14:13);
            v.setBackground(tap(h,current?Home.WHITE:Color.TRANSPARENT,8));
            if(current)v.setElevation(h.dp(1));
            parent.addView(v,h.share(-1));
            if(i+1<labels.length){
                View separator=new View(h);
                if(i!=selected&&i+1!=selected)separator.setBackgroundColor(0xffc6c6cc);
                parent.addView(separator,Math.max(1,h.dp(1)/2),h.dp(16));
            }
        }
    }
    static void searchField(Home h,EditText input){
        input.setSingleLine();input.setTextColor(Home.INK);input.setTextSize(16);
        input.setHintTextColor(0xff707077);input.setPadding(h.dp(10),0,h.dp(8),0);
        input.setBackground(h.box(0xffe5e5eb,11));
        input.setCompoundDrawablesWithIntrinsicBounds(symbol(h,FIND,0xff77777f,18),null,null,null);
        input.setCompoundDrawablePadding(h.dp(7));
        if(android.os.Build.VERSION.SDK_INT>=29){
            GradientDrawable caret=h.box(Home.BLUE,1);caret.setSize(h.dp(2),h.dp(22));
            input.setTextCursorDrawable(caret);
        }
    }
    static void searchClear(Home h,FrameLayout bar,EditText search){
        ImageButton clear=iconButton(h,"清空搜索",CLEAR,18,()->search.setText(""));
        clear.setImageDrawable(symbol(h,CLEAR,0xff85858c,18));clear.setVisibility(View.GONE);
        bar.addView(clear,new FrameLayout.LayoutParams(h.dp(40),-1,Gravity.END));
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int st,int c,int a){}
            public void onTextChanged(CharSequence s,int st,int f,int c){}
            public void afterTextChanged(Editable s){
                clear.setVisibility(s.length()>0?View.VISIBLE:View.GONE);
                search.setPadding(h.dp(10),0,h.dp(s.length()>0?40:10),0);
            }
        });
    }
    static void tabs(Home h,LinearLayout parent,String[] labels,int selected,IntConsumer onSelect){
        parent.removeAllViews();
        for(int i=0;i<labels.length;i++){
            final int index=i;
            boolean current=i==selected;
            FrameLayout tab=new FrameLayout(h);
            TextView label=h.label(labels[i],14,current?Home.BLUE:SECONDARY,current);
            label.setGravity(Gravity.CENTER);label.setSelected(current);label.setFocusable(true);
            label.setOnClickListener(v->onSelect.accept(index));label.setBackground(tap(h,Color.TRANSPARENT,9));
            fit(label,10,14);tab.addView(label,-1,-1);
            if(current){
                View underline=new View(h);underline.setBackground(h.box(Home.BLUE,2));
                tab.addView(underline,new FrameLayout.LayoutParams(h.dp(24),h.dp(3),Gravity.CENTER_HORIZONTAL|Gravity.BOTTOM));
            }
            LinearLayout.LayoutParams size=h.share(-1);
            if(labels.length==6)size.weight=i==0?.83f:i==5?1.17f:1f;
            parent.addView(tab,size);
        }
    }
}
