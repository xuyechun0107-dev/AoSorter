package com.aosorter.home;

import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.AdaptiveIconDrawable;
import android.view.*;
import android.widget.*;
import java.util.*;

/** Soft, continuous corners and light caught at opposing edges of the translucent surfaces. */
final class Glass extends Drawable {
    static final int FOLDER=0,DOCK=1,SEARCH=2,OPEN=3;
    private final Paint fill=new Paint(Paint.ANTI_ALIAS_FLAG),rim=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path contour=new Path();
    private final int kind,surface;
    private final float density;
    Glass(Home h,int kind){
        this(h,kind,h.appearance.surface);
    }
    Glass(Home h,int kind,int surface){
        this.surface=surface;
        this.kind=kind;density=h.getResources().getDisplayMetrics().density;
        rim.setStyle(Paint.Style.STROKE);rim.setStrokeWidth(density*.85f);
    }
    static void outline(Path path,float x,float y,float right,float bottom,float radius){
        float r=Math.min(radius,Math.min(right-x,bottom-y)/2f);
        float c=r*(radius>=(bottom-y)*.5f?.552285f:.65f);
        path.reset();path.moveTo(x+r,y);
        path.lineTo(right-r,y);path.cubicTo(right-r+c,y,right,y+r-c,right,y+r);
        path.lineTo(right,bottom-r);path.cubicTo(right,bottom-r+c,right-r+c,bottom,right-r,bottom);
        path.lineTo(x+r,bottom);path.cubicTo(x+r-c,bottom,x,bottom-r+c,x,bottom-r);
        path.lineTo(x,y+r);path.cubicTo(x,y+r-c,x+r-c,y,x+r,y);path.close();
    }
    @Override protected void onBoundsChange(Rect b){
        int w=b.width(),h=b.height();if(w<=0||h<=0)return;
        float inset=density*.48f;
        float radius=kind==DOCK?.40f*h:kind==SEARCH?h*.5f:kind==OPEN?.16f*w:.31f*w;
        outline(contour,inset,inset,w-inset,h-inset,radius);
        if(surface!=Appearance.GLASS){
            // Transparent mode removes the dock plate. Folders keep a quiet grouping cue.
            fill.setColor(surface==Appearance.FLAT?(kind==OPEN?0xff303541:kind==FOLDER?0xff485363:0xff262d39):
                kind==DOCK?Color.TRANSPARENT:kind==FOLDER?0x26ffffff:kind==OPEN?0x30141b22:0x41000000);
            return;
        }
        int top=kind==FOLDER?0x37effaff:kind==OPEN?0x55edfaff:kind==DOCK?0x30eefaff:0x30e5eff7;
        int low=kind==FOLDER?0x1ad8f2ff:kind==OPEN?0x3acadaeb:kind==DOCK?0x1feaf5dd:0x29d9e8f3;
        fill.setShader(new LinearGradient(0,0,w*.4f,h,top,low,Shader.TileMode.CLAMP));
        rim.setShader(new LinearGradient(0,h,w,0,new int[]{0x50ffffff,0xdac5fbff,0x36ffffff,0x08ffffff,0x28ffffff,0xd5e3ffff,0x38ffffff},
            new float[]{0,.073f,.19f,.52f,.82f,.934f,1},Shader.TileMode.CLAMP));
    }
    @Override public void draw(Canvas canvas){
        int save=canvas.save();canvas.translate(getBounds().left,getBounds().top);
        canvas.drawPath(contour,fill);
        if(surface==Appearance.GLASS)canvas.drawPath(contour,rim);
        canvas.restoreToCount(save);
    }
    @Override public void setAlpha(int a){fill.setAlpha(a);rim.setAlpha(a);invalidateSelf();}
    @Override public void setColorFilter(ColorFilter f){fill.setColorFilter(f);invalidateSelf();}
    @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}

    /** Clip only the exterior. The artwork and adaptive layers come from PackageManager. */
    static ImageView icon(Home h,Home.App app){
        Drawable current=app.image();
        ImageView image=new ImageView(h){
            private final Path clip=new Path(),corners=new Path();
            private final Paint erase=new Paint(Paint.ANTI_ALIAS_FLAG),edgeLight=new Paint(Paint.ANTI_ALIAS_FLAG);
            {
                erase.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_OUT));
                edgeLight.setStyle(Paint.Style.STROKE);
            }
            @Override protected void onSizeChanged(int w,int h,int ow,int oh){
                super.onSizeChanged(w,h,ow,oh);
                float edge=Math.min(w,h);
                if(edge<=0)return;
                outline(clip,(w-edge)*.5f,(h-edge)*.5f,(w+edge)*.5f,(h+edge)*.5f,edge*.31f);
                corners.reset();corners.addRect(-3,-3,w+3,h+3,Path.Direction.CW);corners.addPath(clip);
                corners.setFillType(Path.FillType.EVEN_ODD);
                edgeLight.setStrokeWidth(Math.max(1,edge*.02f));
                edgeLight.setShader(new LinearGradient(0,0,0,h,
                    new int[]{0x65ffffff,0x0dffffff,0x03ffffff,0x2cffffff},
                    new float[]{0,.23f,.64f,1},Shader.TileMode.CLAMP));
                if(app.needsPlate){
                    int pad=Math.round(edge*.066f);setPadding(pad,pad,pad,pad);
                }
            }
            @Override public void draw(Canvas canvas){
                // Unlike clipPath, this mask keeps the antialiased edge on older Android GPUs.
                int save=canvas.saveLayer(0,0,getWidth(),getHeight(),null);
                super.draw(canvas);
                if(getWidth()>=56)canvas.drawPath(clip,edgeLight);
                canvas.drawPath(corners,erase);canvas.restoreToCount(save);
            }
        };
        if(current instanceof AdaptiveIconDrawable){
            AdaptiveIconDrawable icon=(AdaptiveIconDrawable)current;
            // A system circle mask would leave transparent corners on a square surface.
            image.setImageDrawable(new AdaptiveArt(icon.getBackground(),icon.getForeground()));
        }else{
            image.setImageDrawable(current);
            image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            if(app.needsPlate){
                image.setBackgroundColor(0xfff9fbff);
                image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            }
        }
        image.setOutlineProvider(new ViewOutlineProvider(){
            @Override public void getOutline(View v,Outline out){
                float edge=Math.min(v.getWidth(),v.getHeight());
                if(edge<=0){out.setEmpty();return;}
                Path path=new Path();
                outline(path,(v.getWidth()-edge)*.5f,(v.getHeight()-edge)*.5f,
                    (v.getWidth()+edge)*.5f,(v.getHeight()+edge)*.5f,edge*.31f);
                try{out.setConvexPath(path);}catch(IllegalArgumentException invalid){out.setRoundRect(0,0,v.getWidth(),v.getHeight(),edge*.24f);}
            }
        });
        return image;
    }
    private static final class AdaptiveArt extends Drawable {
        private final Drawable background,foreground;
        AdaptiveArt(Drawable bg,Drawable fg){background=bg;foreground=fg;}
        @Override protected void onBoundsChange(Rect b){
            int inset=Math.round(Math.min(b.width(),b.height())*AdaptiveIconDrawable.getExtraInsetFraction());
            Rect dst=new Rect(b);dst.inset(-inset,-inset);
            if(background!=null)background.setBounds(dst);
            if(foreground!=null)foreground.setBounds(dst);
        }
        @Override public void draw(Canvas canvas){
            if(background!=null)background.draw(canvas);
            if(foreground!=null)foreground.draw(canvas);
        }
        @Override public void setAlpha(int a){if(background!=null)background.setAlpha(a);if(foreground!=null)foreground.setAlpha(a);}
        @Override public void setColorFilter(ColorFilter f){}
        @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }
    static View folder(Home h,Board.Tile tile,int size){
        LinearLayout box=h.row(true);box.setBackground(new Glass(h,FOLDER));
        int pad=Math.round(size*.15f);
        box.setPadding(pad,pad,pad,pad);
        for(int y=0;y<3;y++){
            LinearLayout row=h.row(false);
            for(int x=0;x<3;x++){
                int i=y*3+x;
                Home.App app=i<tile.ids.size()?h.apps.get(tile.ids.get(i)):null;
                FrameLayout frame=new FrameLayout(h);
                if(app!=null){
                    int pixels=Math.max(1,Math.round(size*.193f));
                    frame.addView(icon(h,app),new FrameLayout.LayoutParams(pixels,pixels,Gravity.CENTER));
                }
                row.addView(frame,h.share(-1));
            }
            box.addView(row,new LinearLayout.LayoutParams(-1,0,1));
        }
        return box;
    }

    /** Small, short-lived blur of our own home grid, including the actual installed icon colors. */
    static Drawable defocus(Home h,View grid){
        if(h.appearance.surface!=Appearance.GLASS||grid.getWidth()<=0||grid.getHeight()<=0)return null;
        final int width=46,height=Math.max(1,Math.round((float)grid.getHeight()*width/grid.getWidth()));
        Bitmap tiny=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
        Canvas c=new Canvas(tiny);
        c.scale((float)width/grid.getWidth(),(float)height/grid.getHeight());
        try{grid.draw(c);}catch(RuntimeException unsupported){tiny.recycle();return null;}
        soften(tiny);
        android.graphics.drawable.BitmapDrawable result=new android.graphics.drawable.BitmapDrawable(h.getResources(),tiny);
        result.setGravity(Gravity.FILL);result.setFilterBitmap(true);result.setAlpha(130);return result;
    }
    static Bitmap frostedPhoto(Bitmap source){
        // A private reduced copy keeps the saved original sharp, even for tiny source images.
        float scale=240f/Math.max(source.getWidth(),source.getHeight());
        int w=Math.max(1,Math.round(source.getWidth()*scale)),h=Math.max(1,Math.round(source.getHeight()*scale));
        Bitmap tiny=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        new Canvas(tiny).drawBitmap(source,null,new Rect(0,0,w,h),new Paint(Paint.FILTER_BITMAP_FLAG));
        soften(tiny);
        return tiny;
    }
    private static void soften(Bitmap tiny){
        int width=tiny.getWidth(),height=tiny.getHeight();
        int[] pixels=new int[width*height],pass=new int[width*height];
        tiny.getPixels(pixels,0,width,0,0,width,height);
        // Separable, alpha-weighted blur; avoid dark fringes around transparent icons.
        for(int step=0;step<4;step++){
            boolean across=(step&1)==0;
            for(int y=0;y<height;y++)for(int x=0;x<width;x++){
                int a=0,r=0,g=0,b=0;
                for(int k=-2;k<=2;k++){
                    int col=across?x+k:x,row=across?y:y+k;
                    if(col<0||col>=width||row<0||row>=height)continue;
                    int px=pixels[row*width+col],alpha=px>>>24;
                    a+=alpha;r+=(px>>16&255)*alpha;g+=(px>>8&255)*alpha;b+=(px&255)*alpha;
                }
                pass[y*width+x]=a==0?0:Color.argb(a/5,r/a,g/a,b/a);
            }
            int[] temp=pixels;pixels=pass;pass=temp;
        }
        tiny.setPixels(pixels,0,width,0,0,width,height);
    }

    /** Low-frequency color mesh for the app window. Never changes Android's wallpaper. */
    private static Bitmap wallpaper;
    static Drawable backdrop(Home h){
        if(wallpaper==null){
            final int w=176,height=376;
            int[] grid={
                0x4a748b,0x4c7b94,0x739db3,0x94b6c1,0x52a4b9,0x407fa1,0x316b97,
                0x8094a4,0x91acbd,0x87a7bb,0x668da3,0x6cb0c3,0x337db2,0x285e8c,
                0x254b53,0x40717d,0x86a1aa,0x6a94b2,0x8ac2e1,0x72afcb,0x5e8dac,
                0x214949,0x3a6662,0x467989,0x2e6483,0x4889ae,0x82b9cc,0x9cbcca,
                0x36604a,0x546851,0x6a7764,0x8b9590,0x548494,0x466f7c,0x4e7d89,
                0x7c9c43,0x92ae50,0x67754a,0x393e45,0x3c4d4d,0x33575a,0x375e5d,
                0x87994d,0x748d4b,0x829347,0x535a58,0x687d52,0x345e4e,0x355d58,
                0x597449,0x416148,0x48634f,0x536e45,0x7ea946,0x7ba344,0x649345,
                0x2c4a38,0x30583d,0x305c44,0x1b3b36,0x1c3d36,0x538039,0x6f9845,
                0x214636,0x244f3d,0x356043,0x1c3f36,0x285337,0x679547,0x629043,
                0x18352f,0x254638,0x315642,0x31533e,0x396641,0x658c47,0x4f773d};
            int[] pixels=new int[w*height];
            Random rand=new Random(82);
            for(int y=0;y<height;y++){
                float v=y*10f/height;int iy=(int)v;
                for(int x=0;x<w;x++){
                    float u=x*6f/w;int ix=(int)u;
                    int px=0xff000000;
                    float noise=(rand.nextFloat()-.5f)*1.45f;
                    for(int k=0;k<=16;k+=8){
                        float a=0,b=0,c=0,e=0;
                        for(int r=-1;r<=2;r++){
                            int j=Layout.clamp(iy+r,0,10)*7;
                            float val=cubic(grid[j+Math.max(0,ix-1)]>>k&255,grid[j+ix]>>k&255,
                                grid[j+ix+1]>>k&255,grid[j+Math.min(6,ix+2)]>>k&255,u-ix);
                            if(r==-1)a=val;else if(r==0)b=val;else if(r==1)c=val;else e=val;
                        }
                        px|=Layout.clamp(Math.round(cubic(a,b,c,e,v-iy)+noise),0,255)<<k;
                    }
                    pixels[y*w+x]=px;
                }
            }
            wallpaper=Bitmap.createBitmap(pixels,w,height,Bitmap.Config.ARGB_8888);
        }
        android.graphics.drawable.BitmapDrawable d=new android.graphics.drawable.BitmapDrawable(h.getResources(),wallpaper);
        d.setGravity(Gravity.FILL);d.setFilterBitmap(true);d.setDither(true);return d;
    }
    private static float cubic(float a,float b,float c,float e,float x){
        return b+.5f*x*((c-a)+x*((2*a-5*b+4*c-e)+x*(3*(b-c)+e-a)));
    }
}
