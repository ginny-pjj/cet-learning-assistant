from config_data import APIS



def calls_api(api_name,**params):
    if api_name not in APIS:
        return f"错误：不知道{api_name}"
    config=APIS[api_name]
    url=config["url_template"].format(**params,key=config["key"])
    return url
    
    
    