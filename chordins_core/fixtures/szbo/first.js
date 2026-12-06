/**
     * 判断是否是微信环境
     */
function getIsWxClient() {
    var ua = navigator.userAgent.toLowerCase();
    if (ua.match(/MicroMessenger/i) == "micromessenger") {
        return true;
    }
    return false;
};

function autoWxURl() {
    if (getIsWxClient()) {
        window.location.href = "https://m.piaowutong.com/local/112_57/list.html";

    }
}

autoWxURl();
function getUrlParam(key) {
    // 获取参数
    var url = window.location.search;
    // 正则筛选地址栏
    var reg = new RegExp("(^|&)" + key + "=([^&]*)(&|$)");
    // 匹配目标参数
    var result = url.substr(1).match(reg);
    //返回参数值
    return result ? decodeURIComponent(result[2]) : "";
}

var varpageSize = 6;


//Getherforgid();


//行业新闻-会员活动-本院动态-媒体报道
//GetmerberByCategory("596-597-598-599-600");
GetmerberByCategory(F_JsZxpGetmerberByCategory);

//艺教动态
GetyijiaoByCategory(F_JsZxpGetyijiaoByCategory);

//文艺活动
GetyishuByCategory(F_JsZxpGetyishuByCategory);


function Getherforgid() {

    console.log("F_JsOrgId:" + F_JsOrgId + ",F_JsOrgDomain:" + F_JsOrgDomain);
    var content = "";
    if (F_JsOrgId > 0 && F_JsOrgDomain.length > 0) {

		//20210625 重新给在先选座等几个按钮重新赋值
        content = "";

        content += '<tr class="tr2">';
        content += '    <td>';
        content += '        <a href="' + F_JsOrgDomain + '/yp.html"><img src="img/an.png" />票品真伪</a>';
        content += '    </td>';
        content += '    <td>';
        content += '        <a href="' + F_JsOrgDomain + '/process.html?id='+F_JsZxpGetSeatID+'&rid='+F_JsZxpGetSeatRID+'&name=%E5%9C%A8%E7%BA%BF%E9%80%89%E5%BA%A7"><img src="img/xuan.png" />在线选座</a>';
        content += '    </td>';
        content += '</tr>';
        content += '    <tr class="tr2">';
        content += '        <td>';
        content += '            <img src="img/dianzi.png" />电子票';
        content += '            </td>';
        content += '        <td>';
        content += '            <a href="' + F_JsOrgDomain + '/process.html?id='+F_JsZxpGetTrafficID+'&rid='+F_JsZxpGetTrafficRID+'&name=%E5%9C%B0%E5%9B%BE%E5%AF%BC%E8%88%AA"><img src="img/zhi.png" />交通指南</a>';
        content += '        </td>';
        content += '    </tr>';

        $('#tb_process').empty();
        $('#tb_process').append(content);

        ////控制臺内輸出div元素
        //console.info($('#tb_process').html());

    }

}

GetWxDateTicketList("", "", "0", "", "", "", "0", "0", "0", "6");
function GetWxDateTicketList(categorystr, key, dateIndex, startTime, endTime, pricestr, placeid, orderBy, pageIndex, pageSize) {


    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetIndexAdsTickets",
        data: "{'categorystr': '" + categorystr +
            "', 'key': '" + key +
            "', 'dateIndex': '" + dateIndex +
            "', 'startTime': '" + startTime +
            "', 'endTime': '" + endTime +
            "', 'pricestr': '" + pricestr +
            "', 'placeid': '" + placeid +
            "', 'orderBy': '" + orderBy +
            "', 'pageIndex': '" + pageIndex +
            "', 'pageSize': '" + pageSize +
            "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#f1').empty();
        },
        success: function (data) {
            var f = $.parseJSON(data.d);

            if (f.errcode == 0) {
                var content = "";
                var count = 6;
                if (f.totalcount < count) {
                    count = f.totalcount;
                }
                f.totalcount
                for (var i = 0; i < count; i++) {
                    //var a = f.tickets[i].img;
                    //console.log(f.tickets[i].img);
                    var img = f.tickets[i].img;
                    var name = f.tickets[i].name;
                    var DECname = decodeURIComponent(name).replace(/\+/g, " ");
                    var date= f.tickets[i].date;
                    var price = f.tickets[i].price;
                    var link = f.tickets[i].link;

                    //i < f.tickets.length//pc端首页重磅推荐限制展示个数6
                    content += '<div class="xmf">' +
                        '<div class="xm">' + '<a href="' + link+'">' +
                        '<div class="xm_l">' + '<img src="' + img+'"/>' + '</div>' +
                        '<div class="xm_r">' +
                        
                        '<p class="f_bt">' + DECname +'</p>' +
                        
                        '<p class="f_sj">' + date +'</p>' +
                        
                        '<p class="f_jg">￥<span class="bs2">' + price+'</span>起</p>' +
                        '</div>' + '</a>' +
                        '</div>' +
                        
                        '<div class="xmho yinc">' + '<a href="' + link+'">' +
                        
                        '<div class="xm_lho">' + '<img src="' + img+'"/>' + '</div>' +
                        '<div class="xm_rho">' +
                        
                        '<p class="f_bt">' + DECname +'</p>' +
                        
                        '<p class="f_sj">' + date+'</p>' +
                        
                        '<p class="f_jg">￥<span class="bs2">' + price+'</span>起</p>' +
                        '</div>' +
                        '</div>' + '</a>' +
                        '</div>';
                }
                $('#f1').append(content);
                
            }

        },
        error: function (data) {



        }
    });
}



GetWxDateTicketListV5("", "", "0", "0", "0", "4", "", "1");//20210131
function GetWxDateTicketListV5(classify, key, dateIndex, placeid, pageIndex, pageSize, DetailTime, type) {
    var IsHistory;
    if (type == "1") {
        IsHistory = "0";
    } else {
        IsHistory = "1";
    }
    var jsondata = '';
    jsondata += '{';
    jsondata += '"OrgId": "' + F_JsOrgId + '",';

    jsondata += '"SiteId": "' + F_JsSiteId+'",';
    //var SiteId = F_JsSiteId;
    //var stmp = "http://pc.sddjy.org"; 
    //使用一个参数
    //console.log(stmp.slice(10));//从第4个字符开始,截取到最后个字符;返回"nn.cn"

    console.log(F_JsSiteId);
    var ticketclass = classify;
    if (ticketclass) {
        var tcArr = ticketclass.split('_');
        jsondata += '"TicketParentId": "' + tcArr[0] + '",';
        jsondata += '"TicketChildId": "' + tcArr[1] + '",';
    }

    jsondata += '"DateIndex": "' + dateIndex + '",';
    jsondata += '"Key": "' + key + '",';


    jsondata += '"MinPrice": "0",';
    jsondata += '"MaxPrice": "0",';


    jsondata += '"PageIndex": "' + pageIndex + '",';
    jsondata += '"PageSize": "' + pageSize + '",';
    jsondata += '"PlaceId": "' + placeid + '",';
    jsondata += '"DetailTime": "' + DetailTime + '",';
    jsondata += '"IsHistory": "' + IsHistory + '",';
    jsondata += '"SortBy": "' + 1 + '",';
    jsondata += '"TicketStatusId": "0"';
    jsondata += '}';

    $.ajax({
        type: "POST",
        url: "/MService.asmx/searchV5",
        data: "{'jsondata': '" + jsondata + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#f2').empty();
            
        },
        success: function (data) {
            var f = $.parseJSON(data.d);

            var content = "";
            console.log(f);
            for (var i = 0; i < f[0][5].length; i++) {
                var pr = f[0][5][i][5];
                //console.log(pr);
                var arr = pr.split("元");
                arr = pr.split("套票");//套票
                arr = arr[0].split(' ');
                var price = arr[0].split('/');
                var minval = arrayMin(price);

                content += '<div class="xmf">' +
                    '<div class="xm">' +
                    '<div class="xm_l">' + '<img src="' + f[0][5][i][4] + '"/>' + '</div>' +
                    '<div class="xm_r">' +
                    '<p class="f_bt">' + decodeURIComponent(f[0][5][i][1]).replace(/\+/g, " ") + '</p>' +
                    '<p class="f_sj">' + decodeURIComponent(f[0][5][i][2]).replace(/\+/g, " ") + '</p>' +
                    //'<p class="f_jg">￥<span class="bs2">' + arr[0] + '</span>起</p>' +
                    '<p class="f_jg">￥<span class="bs2">' + minval + '</span>起</p>' +
                    '</div>' +
                    '</div>' +
                    '<div class="xmho yinc">' + '<a href="' + f[0][5][i][0] + '">' +
                    '<div class="xm_lho">' + '<img src="' + f[0][5][i][4] + '"/>' + '</div>' +
                    '<div class="xm_rho">' +
                    '<p class="f_bt">' + decodeURIComponent(f[0][5][i][1]).replace(/\+/g, " ") + '</p>' +
                    '<p class="f_sj">' + decodeURIComponent(f[0][5][i][2]).replace(/\+/g, " ") + '</p>' +
                    //'<p class="f_jg">￥<span class="bs2">' + arr[0] + '</span>起</p>' +
                    '<p class="f_jg">￥<span class="bs2">' + minval + '</span>起</p>' +
                    '</div>' +
                    '</div>' + '</a>' +
                    '</div>';
            }
            $('#f2').append(content);


        },
        error: function (data) {



        }
    });
}

// 查找数组中最小值
function arrayMin(arrs) {
    var min = arrs[0];
    for (var i = 1, ilen = arrs.length; i < ilen; i += 1) {
        if (parseInt(arrs[i]) < parseInt(min)) {
            min = arrs[i];
        }
    }
    return min;
}
// 代码测试

function gotickets(a) {
    window.location.href = "ticketlist.html";
}



function GetNewsByCategory(categoryId) {
    var varpageIndex = getUrlParam("pageIndex");
    if (varpageIndex == "") {
        varpageIndex = "0";
    } else {
        varpageIndex = varpageIndex - 1;
    }
    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetNewsByCategory",
        data: "{'orgId': '" + F_JsOrgId +
            "', 'pageIndex': '" + varpageIndex +
            "', 'pageSize': '" + varpageSize +
            "', 'categoryId': '" + categoryId +
            "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#tab1a').empty();
        },
        success: function (g) {

            var f = $.parseJSON(g.d);

            if (f.errcode == 0) {
                var allcount = parseInt(f.totalcount);
                // var allp = parseInt(allcount / 10) + 1;
                var allp = 8;
                var content = "";
                var news = "";
                for (var j = 0; j < f.news.length; j++) {
                    var date1 = f.news[j].displaydate;
                    var arr = date1.split('/');
                    var date2 = arr[1] + "." + arr[2];
                    news += '<li><div class="news-fonts" style="width: 220px; height: 28px; overflow: hidden;"><a href="view.html?cid=' + categoryId + '&id=' + f.news[j].id + '">' + f.news[j].title + '</a></div><div class="news-day">' + date2 + '</div></li>';
                }
                news += '<li style="background-image: none;"><div class="news-day"><a href="/newslist.html">更多...</a></div></li>';
                $('#tab1a').append(news);
            }
            else {
                alert(f.errmsg);
            }
        },
        error: function (c) {
            alert(c);
        },

        complete: function () { }
    })
}

//GetNewsByCategory("0");




function GetmerberByCategory(categoryId) {
    var varpageIndex = getUrlParam("pageIndex");
    if (varpageIndex == "") {
        varpageIndex = "0";
    } else {
        varpageIndex = varpageIndex - 1;
    }
    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetNewsByMultiCategory",
        data: "{'orgId': '" + F_JsOrgId +
            "', 'pageIndex': '" + varpageIndex +
            "', 'pageSize': '" + varpageSize +
            "', 'categoryIdStr': '" + categoryId +
            "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#newnews').empty();
        },
        success: function (g) {

            var f = $.parseJSON(g.d);

            if (f.errcode == 0) {
                console.info(f.news[0].img); 
                if (f.news.length > 0) {
                    var news = "";
                    var url = "view.html?cid=" + categoryId + "&id=" + f.news[0].id;

                    news += "<div class=\"c2_p\" >";

                    news += "<img  style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" width=\"320\" height=\"160\" src=\"" + f.news[0].img + "\" /><p style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" class=\"c2_word\">";
                    news += f.news[0].title + '</p></div>';
                    news += '<div class="c3_w"><ul>';
                    for (var j = 1; j < f.news.length; j++) {
                        news += '<li><a href="/view.html?cid=' + categoryId + '&id=' + f.news[j].id + '" class="c3_word">·&nbsp;' + f.news[j].title + '</a></li>';
                    }

                    news += '</ul></div>';

                    // alert(news);
                    $('#newnews').append(news);
                    //控制臺内輸出div元素
                    var divA = document.getElementById("newnews");
                    console.info(divA);
                }

            }
            else {
                alert(f.errmsg);
            }
        },
        error: function (c) {
            alert(c);
        },

        complete: function () { }
    })
}

//GetmerberByCategory("333-334-335-396");



function GetyijiaoByCategory(categoryId) {
    var varpageIndex = getUrlParam("pageIndex");
    if (varpageIndex == "") {
        varpageIndex = "0";
    } else {
        varpageIndex = varpageIndex - 1;
    }
    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetNewsByMultiCategory",
        data: "{'orgId': '" + F_JsOrgId +
            "', 'pageIndex': '" + varpageIndex +
            "', 'pageSize': '" + varpageSize +
            "', 'categoryIdStr': '" + categoryId +
            "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#yijiao').empty();
        },
        success: function (g) {

            var f = $.parseJSON(g.d);

            if (f.errcode == 0) {

                //console.log('f.news.length=' + f.news.length);

                if (f.news.length > 0) {
                    var news = "";
                    var url = "view.html?cid=" + categoryId + "&id=" + f.news[0].id;

                    news += "<div class=\"c2_p\" >";

                    news += "<img  style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" width=\"320\" height=\"160\" src=\"" + f.news[0].img + "\" /><p style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" class=\"c2_word\">";
                    news += f.news[0].title + '</p></div>';
                    news += '<div class="c3_w"><ul>';
                    for (var j = 1; j < f.news.length; j++) {
                        news += '<li><a href="/view.html?cid=' + categoryId + '&id=' + f.news[j].id + '" class="c3_word">·&nbsp;' + f.news[j].title + '</a></li>';
                    }

                    news += '</ul></div>';

                    //alert(news);
                    $('#yijiao').append(news);

                    // $('#div_test').attr("onclick", "redirectyijiao();");
                    // $('#img_test').attr("onclick", "redirectyijiao();");
                }
            }
            else {
                alert(f.errmsg);
            }
        },
        error: function (c) {
            alert(c);
        },

        complete: function () { }
    })
}

//GetyijiaoByCategory("419-420-421-422");



function GetyishuByCategory(categoryId) {
    var varpageIndex = getUrlParam("pageIndex");
    if (varpageIndex == "") {
        varpageIndex = "0";
    } else {
        varpageIndex = varpageIndex - 1;
    }
    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetNewsByMultiCategory",
        data: "{'orgId': '" + F_JsOrgId +
            "', 'pageIndex': '" + varpageIndex +
            "', 'pageSize': '" + varpageSize +
            "', 'categoryIdStr': '" + categoryId +
            "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#yishu').empty();
        },
        success: function (g) {

            var f = $.parseJSON(g.d);

            if (f.errcode == 0) {

                if (f.news.length > 0) {
                    var news = "";
                    var url = "view.html?cid=" + categoryId + "&id=" + f.news[0].id;

                    news += "<div class=\"c2_p\" >";

                    news += "<img  style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" width=\"320\" height=\"160\" src=\"" + f.news[0].img + "\" /><p style=\"cursor:pointer\" onclick=\"window.location.href='/view.html?cid=" + categoryId + "&id=" + f.news[0].id + "'\" class=\"c2_word\">";
                    news += f.news[0].title + '</p></div>';
                    news += '<div class="c3_w"><ul>';
                    for (var j = 1; j < f.news.length; j++) {
                        news += '<li><a href="/view.html?cid=' + categoryId + '&id=' + f.news[j].id + '" class="c3_word">·&nbsp;' + f.news[j].title + '</a></li>';
                    }

                    news += '</ul></div>';

                    $('#yishu').append(news);
                }
            }
            else {
                alert(f.errmsg);
            }
        },
        error: function (c) {
            alert(c);
        },

        complete: function () { }
    })
}

//GetyishuByCategory("418");


function Getvideo(positionid) {

    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetAds",
        data: "{'orgid':'" + F_JsOrgId + "','positionid':'" + positionid + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#video').empty();
        },
        success: function (g) {
            var d = $.parseJSON(g.d);
            var errCode = parseInt(d.errcode);
            if (errCode == 0) {
                if (d.ads.length > 0) {
                    var obj = d.ads[0];
                    // document.getElementById("mainvideo").src = obj.link;

                    var content = '<iframe frameborder="0"  src="' + obj.link + '" allowfullscreen="true"  width="350" height="200" align="middle"></iframe>';
                    //var content = '<iframe frameborder="0"  src="http://player.youku.com/embed/XMzM1NTAzNzE5Mg==" allowfullscreen="true"  width="350" height="200" align="middle"></iframe>';
                    // <iframe height=498 width=510 src='http://player.youku.com/embed/XMzM1NTAzNzE5Mg==' frameborder=0 'allowfullscreen'></iframe>
                    //console.log(content);
                    $('#video').append(content);
                }
            }

        },
        error: function (c) {
            alert(c);

        },

        complete: function () { }
    })
}

function GetAds(positionid) {

    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetAds",
        data: "{'orgid':'" + F_JsOrgId+"','positionid':'" + positionid + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#banner').empty();
        },
        success: function (g) {
            var d = $.parseJSON(g.d);
            var errCode = parseInt(d.errcode);
            if (errCode == 0) {
                var content = '<div class="slider7">';
                for (var j = 0; j < d.ads.length; j++) {
                    content += '<div class="slide" >';
                    content += '<a href="' + d.ads[j].link + '" >';
                    content += '<img src="' + d.ads[j].photourl + '" alt="' + d.ads[j].name + '" >';
                    content += "</a>";
                    content += '<p class ="bx-title">' + d.ads[j].name + '</p>';
                    content += '</div>';
                    //  content += '<li><a href="' + d.ads[j].link + '" target="_blank"><img src="' + d.ads[j].photourl + '" thumb="" alt="' + d.ads[j].name + '" text="' + d.ads[j].name + '" /></a></li>';
                }
                content += '</div>';

                // alert(content);
                $('#banner').append(content);
                $(document).ready(function () {
                    $('.slider7').bxSlider({
                        mode: 'horizontal',
                        captions: true,
                        auto: true,
                        pause: 5000,
                        speed: 500,
                        autoHover: true,
                        infiniteLoop: true,
                        pagerType: 'full',
                        hideControlOnEnd: true,
                        pagerLocation: 'top',
                        hideControlOnEnd: true,
                        infiniteLoop: true
                    });
                });
            }

        },
        error: function (c) {
            alert(c);

        },

        complete: function () { }
    })
}

function GetzhanAds(positionid) {

    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetAds",
        data: "{'orgid':'" + F_JsOrgId +"','positionid':'" + positionid + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#c3_hz').empty();
        },
        success: function (g) {
            var d = $.parseJSON(g.d);
            var errCode = parseInt(d.errcode);
            if (errCode == 0) {
                var content = '<div >';
                for (var j = 0; j < d.ads.length; j++) {
                    content += '<div class="hzzs"><div class="zs_l"><p class="hz_bt"><span class="bs3"><a href="' + d.ads[j].link + '">' + d.ads[j].name + '</a></span></p><p class="hz_bty"></p><p class="hz_js">' + d.ads[j].desc + '</p></div><div class="zs_r"><img src="' + d.ads[j].photourl + '"/></div></div>';
                    //  content += '<li><a href="' + d.ads[j].link + '" target="_blank"><img src="' + d.ads[j].photourl + '" thumb="" alt="' + d.ads[j].name + '" text="' + d.ads[j].name + '" /></a></li>';
                }
                content += '</div>';
                $('#c3_hz').append(content);

                //  		合作伙伴
                var btnl = document.getElementById("c3_lbtn");
                var btnr = document.getElementById("c3_rbtn");
                var hz = document.getElementById("c3_hz")
                btnl.onclick = function () {
                    hz.style.left = parseInt(hz.style.left) + 730 + "px";
                    if (parseInt(hz.style.left) > 0) {
                        hz.style.left = "-1460px"
                    }
                }
                btnr.onclick = function () {
                    hz.style.left = parseInt(hz.style.left) - 730 + "px";
                    if (parseInt(hz.style.left) <= -2190) {
                        hz.style.left = "0px"
                    }
                }
            }

        },
        error: function (c) {
            alert(c);

        },

        complete: function () { }
    })
}

function GetRightAds(positionid) {

    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetAds",
        data: "{'orgid':'" + F_JsOrgId +"','positionid':'" + positionid + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            $('#banner').empty();
        },
        success: function (g) {
            var d = $.parseJSON(g.d);
            var errCode = parseInt(d.errcode);
            if (errCode == 0) {
                var content = '';
                for (var j = 0; j < d.ads.length; j++) {
                    content += '<li><a href="' + d.ads[j].link + '" target="_blank"><img title="' + d.ads[j].name + '" src="' + d.ads[j].photourl + '" width="288" height="134"></a></li>';
                }
                $('#banner').append(content);
            }

        },
        error: function (c) {
            alert(c);

        },

        complete: function () { }
    })
}

function GetdownAds(positionid) {

    $.ajax({
        type: "POST",
        url: "/MService.asmx/GetAds",
        data: "{'orgid':'" + F_JsOrgId +"','positionid':'" + positionid + "'}",
        contentType: "application/json; charset=utf-8",
        dataType: "json",
        beforeSend: function () {
            //$('#scrollDiv').empty();
            
            $('#content2').empty();
        },
        success: function (g) {
            var d = $.parseJSON(g.d);
            var errCode = parseInt(d.errcode);
            if (errCode == 0) {
                var content = '<ul>';
                for (var j = 0; j < d.ads.length; j++) {
                    content += '<li><a href="' + d.ads[j].link + '" target="_blank"><img title="' + d.ads[j].name + '" src="' + d.ads[j].photourl + '" ></a></li>';
                }
                content += '</ul>';
                //$('#scrollDiv').append(content);
                $('#content2').append(content);
            }

        },
        error: function (c) {
            alert(c);

        },

        complete: function () { }
    })
}


