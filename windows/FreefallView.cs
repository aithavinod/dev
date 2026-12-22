using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Automation;
using System.Windows.Automation.Text;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using System.Linq;
class View {
 struct R{public int left,top,right,bottom;}
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h,out R rect);
 [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="SendMessageTimeoutW")] static extern IntPtr ReadLine(IntPtr h,uint msg,IntPtr index,IntPtr buf,uint flags,uint timeout,out IntPtr result);
 static string Line(IntPtr h,int index){
    var buf=Marshal.AllocHGlobal(16384);
    try{
      Marshal.WriteInt16(buf,8192);
      IntPtr n;
      if(ReadLine(h,0xc4,(IntPtr)index,buf,2,800,out n)==IntPtr.Zero || (int)n>=8192)throw new Exception();
      return Marshal.PtrToStringUni(buf,(int)n);
    }finally{Marshal.FreeHGlobal(buf);}
 }
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool EnumWindows(Callback cb,IntPtr arg);
 delegate bool Callback(IntPtr h,IntPtr arg);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out int id);
 [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h,int cmd);
 [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr h,uint m,IntPtr w,IntPtr l,uint flags,uint timeout,out IntPtr result);
 static int Msg(IntPtr h,uint msg,int w){
   IntPtr r;
   if(SendMessageTimeout(h,msg,(IntPtr)w,IntPtr.Zero,2,700,out r)==IntPtr.Zero)throw new Exception();
   return unchecked((int)r.ToInt64());
 }
 static void Main(string[] a){
  try{
   var ids=new HashSet<int>(Process.GetProcessesByName(a[0]).Select(p=>p.Id));
   var wins=new List<IntPtr>();
   EnumWindows((h,z)=>{int id;GetWindowThreadProcessId(h,out id);if(ids.Contains(id)&&IsWindowVisible(h)&&GetWindow(h,4)==IntPtr.Zero)wins.Add(h);return true;},IntPtr.Zero);
   if(wins.Count!=1||IsIconic(wins[0]))throw new Exception();
   var root=AutomationElement.FromHandle(wins[0]);
   var cells=root.FindAll(TreeScope.Descendants,new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit),new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Document)));
   var editors=new List<AutomationElement>();
   foreach(AutomationElement el in cells){
    var c=el.Current;
    if(!c.IsPassword&&!c.IsOffscreen&&c.BoundingRectangle.Height>55 && c.BoundingRectangle.Width>60)editors.Add(el);
   }
   if(editors.Count!=1)throw new Exception();
   var e=editors[0];var rect=e.Current.BoundingRectangle;
   var hnd=new IntPtr(e.Current.NativeWindowHandle);
   var tag=wins[0]+"-"+hnd;
   var name=e.Current.ClassName.ToLowerInvariant();
   if(hnd!=IntPtr.Zero && (name=="edit"||name.StartsWith("windowsforms10.edit"))){
    R client;if(!GetClientRect(hnd,out client))throw new Exception();IntPtr buf=Marshal.AllocHGlobal(16),rr;try{if(SendMessageTimeout(hnd,0xb2,IntPtr.Zero,buf,2,700,out rr)==IntPtr.Zero)throw new Exception();client.bottom=Math.Min(client.bottom,Marshal.ReadInt32(buf,12));}finally{Marshal.FreeHGlobal(buf);}int first=Msg(hnd,0xce,0),count=Msg(hnd,0xba,0);
    int last=first-1;
    Func<int,int> y=n=>{int index=Msg(hnd,0xbb,n);if(index<0)throw new Exception();int pos=Msg(hnd,0xd6,index);if(pos==-1)throw new Exception();return pos>>16;};
    if(count==1)throw new Exception();
    int height=first+1<count?y(first+1)-y(first):y(first)-y(first-1);
    if(height<=0)throw new Exception();
    for(int i=first;i<count&&i<first+500;i++){
      int top=y(i);
      if(top<0||top+height>client.bottom)break;
      last=i;
    }
    if(last<first)throw new Exception();
    if(a[1]=="text"){
      bool ok=false;
      for(int i=first;i<=last;i++)if(Line(hnd,i).IndexOf(a[2],StringComparison.OrdinalIgnoreCase)>=0){ok=true;break;}
      Console.WriteLine("{0} {1} {2} 0",tag,first,ok?1:0);return;
    }
    Console.WriteLine("{0} {1} {2} {3}",tag,first+1,last+1,count);return;
   }
   var pattern=(TextPattern)e.GetCurrentPattern(TextPattern.Pattern);
   var ranges=pattern.GetVisibleRanges();
   if(ranges.Length!=1)throw new Exception();
   var visible=ranges[0];
   var doc=pattern.DocumentRange;
   var prefix=doc.Clone();
   prefix.MoveEndpointByRange(TextPatternRangeEndpoint.End,visible,TextPatternRangeEndpoint.Start);
   string before=prefix.GetText(2000001);
   if(before.Length>2000000)throw new Exception();
   var bounds=visible.GetBoundingRectangles();
   if(bounds.Length==0)throw new Exception();
   if(a[1]=="text"){
    var hit=visible.FindText(a[2],false,true);
    bool found=hit!=null && hit.GetBoundingRectangles().Any(b=>rect.Contains(b));
    Console.WriteLine("{0} {1} {2} 0",tag,before.Length,found?1:0);return;
   }
   var start=1+Regex.Matches(before,@"\r\n|\r|\n").Count;
   string shown=visible.GetText(200001);
   if(shown.Length>200000||String.IsNullOrEmpty(shown))throw new Exception();
   int lines=Regex.Split(shown.TrimEnd('\r','\n'),@"\r\n|\r|\n").Length;
   int end=start+lines-1;
   if(bounds[0].Top<rect.Top)start++;
   if(bounds[bounds.Length-1].Bottom>rect.Bottom)end--;
   if(end<start)throw new Exception();
   Console.WriteLine("{0} {1} {2} 0",tag,start,end);
  }catch{Environment.ExitCode=2;}
 }
}
