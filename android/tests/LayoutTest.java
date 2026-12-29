package com.aosorter.home;
import java.util.*;
public class LayoutTest {
    public static void main(String[] args) throws Exception {
        Layout model=new Layout();
        List<String> selected=Arrays.asList("a","b");
        model.move(selected,"工作");
        assert model.group("a","其他").equals("工作");
        assert model.group("b","办公").equals("工作");
        assert model.group("c","工具").equals("工具");
        model.move(selected,null);
        assert model.group("b","办公").equals("办公");
        assert model.toggle(selected);
        assert model.toggle(Arrays.asList("b","c","d"));
        assert model.favorites.equals(Arrays.asList("a","b","c","d"));
        assert !model.toggle(Arrays.asList("a","e"));
        assert model.favorites.size()==4&&!model.favorites.contains("e");
        assert model.toggle(selected);
        assert model.favorites.equals(Arrays.asList("c","d"));
        model.move(selected,"新建");
        model.retain(new HashSet<>(Arrays.asList("b","c")));
        assert model.favorites.equals(Collections.singletonList("c"));
        assert model.manual.equals(Collections.singletonMap("b","新建"));
        String previous=model.snapshot();
        model.move(selected,"生活");
        model.toggle(Collections.singletonList("a"));
        Layout reopened=new Layout();
        reopened.restore(model.snapshot());
        assert reopened.manual.equals(model.manual);
        assert reopened.favorites.equals(model.favorites);
        reopened.restore(previous);
        assert reopened.favorites.equals(Collections.singletonList("c"));
        assert reopened.manual.equals(Collections.singletonMap("b","新建"));
        System.out.println("17 layout assertions passed including restore and undo snapshots");
    }
}
